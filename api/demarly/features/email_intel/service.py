"""Business logic for Eldrion Unified Personal & Company Email Intelligence.

Reuses `demarly.secrets` (Fernet-encrypted OAuth credentials), `connectors.approvals`
(CAS founder-approval send gates), `intelligence.service.assemble_context(include_shared=False)`,
`growth_pipeline_items` (Workflow B), and `activity_log`.
Never exposes OAuth tokens, never cross-uses Personal vs Company identities, and always
requires explicit founder approval before sending any email.
"""

from __future__ import annotations

import os
from typing import Any
from uuid import UUID, uuid4

from asyncpg import ForeignKeyViolationError, UniqueViolationError

from demarly import db, secrets
from demarly.activity import log_activity
from demarly.errors import BadRequest, Conflict, Forbidden, NotFound
from demarly.features.connectors import approvals as connector_approvals
from demarly.features.intelligence import service as intel_service
from demarly.ids import new_public_id

from . import classifier, providers


def oauth_status() -> dict[str, Any]:
    gmail_ok = bool(providers.oauth_client_config("gmail") or os.environ.get("COMPOSIO_API_KEY"))
    outlook_ok = bool(providers.oauth_client_config("outlook") or os.environ.get("COMPOSIO_API_KEY"))
    return {
        "gmail": "configured" if gmail_ok else "blocked_unconfigured",
        "outlook": "configured" if outlook_ok else "blocked_unconfigured",
        "gmail_missing": providers.missing_env_vars("gmail"),
        "outlook_missing": providers.missing_env_vars("outlook"),
    }


async def start_oauth(
    tenant_id: UUID,
    user_id: UUID,
    *,
    provider: str,
    redirect_uri: str,
    address_hint: str = "",
) -> dict[str, Any]:
    if provider not in ("gmail", "outlook"):
        raise BadRequest("OAuth is supported for gmail and outlook only.")
    return await providers.build_authorization_url(
        tenant_id, user_id, provider=provider, redirect_uri=redirect_uri, address_hint=address_hint
    )


async def complete_oauth(
    tenant_id: UUID,
    user_id: UUID,
    *,
    provider: str,
    code: str,
    state: str,
    address: str = "",
) -> dict[str, Any]:
    import json

    state_data = await providers.consume_oauth_state(tenant_id, provider, state, user_id=user_id)
    tokens = await providers.exchange_code_for_tokens(
        provider,
        code=code,
        redirect_uri=str(state_data["redirect_uri"]),
    )
    resolved_address = (address or str(state_data.get("address_hint") or "")).strip().lower()
    if not resolved_address:
        raise BadRequest("Email address is required to complete OAuth connection.")
    secret_key = f"email/oauth/{uuid4().hex}"
    await secrets.put_secret(tenant_id, secret_key, json.dumps(tokens))
    row = await db.fetchrow(
        """
        INSERT INTO email_accounts (
            tenant_id, provider, address, display_name, oauth_secret_key, scopes, status, created_by
        )
        VALUES ($1, $2, $3, $4, $5, $6, 'connected', $7)
        ON CONFLICT (tenant_id, lower(address)) DO UPDATE
        SET oauth_secret_key = EXCLUDED.oauth_secret_key,
            status = 'connected',
            scopes = EXCLUDED.scopes
        RETURNING id, provider, address, display_name, scopes, autonomy_level,
                  status, last_sync_at, (length(oauth_secret_key) > 0) AS has_credentials, created_at
        """,
        tenant_id,
        provider,
        resolved_address,
        resolved_address,
        secret_key,
        [s for s in str(tokens.get("scope") or "").split() if s][:15],
        user_id,
    )
    await log_activity(
        tenant_id,
        actor_type="user",
        actor_id=user_id,
        action="email.oauth.connected",
        entity_type="email_account",
        entity_id=row["id"],
        details={"provider": provider, "address": resolved_address},
    )
    return dict(row)


async def sync_account(tenant_id: UUID, user_id: UUID, account_id: UUID, *, max_results: int = 20) -> dict[str, Any]:
    acc = await db.fetchrow(
        "SELECT id, provider, address, oauth_secret_key, status FROM email_accounts WHERE tenant_id = $1 AND id = $2",
        tenant_id,
        account_id,
    )
    if acc is None:
        raise NotFound("Email account not found in this workspace.")
    if acc["provider"] not in ("gmail", "outlook"):
        return {"synced": 0, "skipped_duplicates": 0, "status": "local_test_no_sync"}
    if not acc["oauth_secret_key"]:
        return {
            "synced": 0,
            "skipped_duplicates": 0,
            "status": "blocked_unconfigured",
            "message": "No OAuth credentials stored for this mailbox.",
        }
    fetched = await providers.fetch_messages(
        tenant_id, acc["oauth_secret_key"], acc["provider"], max_results=max_results
    )
    synced = 0
    duplicates = 0
    for msg in fetched:
        try:
            await ingest_message(tenant_id, {"account_id": account_id, **msg})
            synced += 1
        except Conflict:
            duplicates += 1
    await db.execute(
        "UPDATE email_accounts SET last_sync_at = now() WHERE tenant_id = $1 AND id = $2",
        tenant_id,
        account_id,
    )
    await log_activity(
        tenant_id,
        actor_type="user",
        actor_id=user_id,
        action="email.account.synced",
        entity_type="email_account",
        entity_id=account_id,
        details={"provider": acc["provider"], "synced": synced, "duplicates": duplicates},
    )
    return {"synced": synced, "skipped_duplicates": duplicates, "status": "ok"}


async def _tenant_kind(tenant_id: UUID) -> str:
    kind = await db.fetchval("SELECT kind FROM tenants WHERE id = $1", tenant_id)
    if kind is None:
        raise NotFound("Workspace not found.")
    return str(kind)


async def list_accounts(tenant_id: UUID) -> list[dict[str, Any]]:
    rows = await db.fetch(
        """
        SELECT id, provider, address, display_name, scopes, autonomy_level,
               status, last_sync_at, (length(oauth_secret_key) > 0) AS has_credentials, created_at
        FROM email_accounts
        WHERE tenant_id = $1 AND status <> 'disconnected'
        ORDER BY created_at
        """,
        tenant_id,
    )
    return [dict(r) for r in rows]


async def connect_account(tenant_id: UUID, user_id: UUID, data: dict[str, Any]) -> dict[str, Any]:
    secret_key = ""
    if data.get("oauth_token"):
        secret_key = f"email/oauth/{uuid4().hex}"
        await secrets.put_secret(tenant_id, secret_key, data["oauth_token"])
    status = "connected" if (data["provider"] == "local_test" or secret_key) else "pending_oauth"
    try:
        row = await db.fetchrow(
            """
            INSERT INTO email_accounts (
                tenant_id, provider, address, display_name, oauth_secret_key, scopes, status, created_by
            )
            VALUES ($1, $2, $3, $4, $5, $6, $7, $8)
            RETURNING id, provider, address, display_name, scopes, autonomy_level,
                      status, last_sync_at, (length(oauth_secret_key) > 0) AS has_credentials, created_at
            """,
            tenant_id,
            data["provider"],
            data["address"].strip().lower(),
            data.get("display_name", "").strip(),
            secret_key,
            list(data.get("scopes") or []),
            status,
            user_id,
        )
    except UniqueViolationError as exc:
        raise Conflict("Email account already connected in this workspace.") from exc
    await log_activity(
        tenant_id,
        actor_type="user",
        actor_id=user_id,
        action="email.account.connected",
        entity_type="email_account",
        entity_id=row["id"],
        details={"provider": row["provider"], "address": row["address"], "status": row["status"]},
    )
    return dict(row)


async def disconnect_account(tenant_id: UUID, user_id: UUID, account_id: UUID) -> None:
    row = await db.fetchrow(
        "SELECT id, oauth_secret_key FROM email_accounts WHERE tenant_id = $1 AND id = $2",
        tenant_id,
        account_id,
    )
    if row is None:
        raise NotFound("Email account not found in this workspace.")
    if row["oauth_secret_key"]:
        await secrets.delete_secret(tenant_id, row["oauth_secret_key"])
    await db.execute(
        "UPDATE email_accounts SET status = 'disconnected', oauth_secret_key = '' WHERE tenant_id = $1 AND id = $2",
        tenant_id,
        account_id,
    )
    await log_activity(
        tenant_id,
        actor_type="user",
        actor_id=user_id,
        action="email.account.disconnected",
        entity_type="email_account",
        entity_id=account_id,
    )


async def ingest_message(tenant_id: UUID, data: dict[str, Any]) -> dict[str, Any]:
    """Ingest and deterministically classify a message strictly inside `tenant_id`."""
    kind = await _tenant_kind(tenant_id)
    acc = await db.fetchrow(
        "SELECT id, address FROM email_accounts WHERE tenant_id = $1 AND id = $2 AND status = 'connected'",
        tenant_id,
        data["account_id"],
    )
    if acc is None:
        raise Forbidden("Email account not found or not connected in this workspace.", code="mailbox_forbidden")

    cls = classifier.classify_message(data["subject"], data.get("body_text", ""), workspace_kind=kind)
    status = "quarantined" if cls["is_phishing_suspect"] else "open"

    thread = await db.fetchrow(
        """
        INSERT INTO email_threads (
            tenant_id, account_id, provider_thread_id, subject, priority, category, summary,
            is_phishing_suspect, phishing_signals, untrusted_flags, action_items,
            opportunity_detected, status, last_message_at
        )
        VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10, $11, $12, $13, now())
        ON CONFLICT (tenant_id, account_id, provider_thread_id)
        DO UPDATE SET unread_count = email_threads.unread_count + 1,
                      last_message_at = now(),
                      is_phishing_suspect = email_threads.is_phishing_suspect OR EXCLUDED.is_phishing_suspect
        RETURNING *
        """,
        tenant_id,
        acc["id"],
        data["provider_thread_id"],
        data["subject"].strip(),
        cls["priority"],
        cls["category"],
        cls["safe_summary"],
        cls["is_phishing_suspect"],
        cls["phishing_signals"],
        cls["untrusted_flags"],
        cls["action_items"],
        cls["opportunity_detected"],
        status,
    )
    try:
        msg = await db.fetchrow(
            """
            INSERT INTO email_messages (
                tenant_id, account_id, thread_id, provider_message_id, direction,
                sender, recipients, subject, body_text, untrusted_flags
            )
            VALUES ($1, $2, $3, $4, 'inbound', $5, $6, $7, $8, $9)
            RETURNING id, thread_id, provider_message_id, sender, subject, untrusted_flags, received_at
            """,
            tenant_id,
            acc["id"],
            thread["id"],
            data["provider_message_id"],
            data["sender"].strip(),
            list(data.get("recipients") or []),
            data["subject"].strip(),
            data.get("body_text", ""),
            cls["untrusted_flags"],
        )
    except UniqueViolationError as exc:
        raise Conflict("Duplicate provider message ID for this account.") from exc
    return {"thread": dict(thread), "message": dict(msg), "classification": cls}


async def list_threads(tenant_id: UUID, *, priority: str | None = None) -> list[dict[str, Any]]:
    rows = await db.fetch(
        """
        SELECT t.*, a.address AS account_address, a.provider AS account_provider
        FROM email_threads t
        JOIN email_accounts a ON a.tenant_id = t.tenant_id AND a.id = t.account_id
        WHERE t.tenant_id = $1 AND ($2::text IS NULL OR t.priority = $2)
        ORDER BY
            CASE t.priority
                WHEN 'urgent' THEN 0 WHEN 'important' THEN 1 WHEN 'requires_reply' THEN 2
                WHEN 'follow_up' THEN 3 WHEN 'informational' THEN 4 ELSE 5
            END,
            t.last_message_at DESC
        LIMIT 100
        """,
        tenant_id,
        priority,
    )
    return [dict(r) for r in rows]


async def get_thread(tenant_id: UUID, thread_id: UUID) -> dict[str, Any]:
    thread = await db.fetchrow(
        """
        SELECT t.*, a.address AS account_address, a.provider AS account_provider
        FROM email_threads t
        JOIN email_accounts a ON a.tenant_id = t.tenant_id AND a.id = t.account_id
        WHERE t.tenant_id = $1 AND t.id = $2
        """,
        tenant_id,
        thread_id,
    )
    if thread is None:
        raise NotFound("Email thread not found in this workspace.")
    messages = await db.fetch(
        "SELECT * FROM email_messages WHERE tenant_id = $1 AND thread_id = $2 ORDER BY received_at ASC",
        tenant_id,
        thread_id,
    )
    return {**dict(thread), "messages": [dict(m) for m in messages]}


async def create_draft(tenant_id: UUID, user_id: UUID, data: dict[str, Any]) -> dict[str, Any]:
    """Draft a reply strictly scoped to `tenant_id` (zero cross-workspace identity mixing)."""
    kind = await _tenant_kind(tenant_id)
    acc = await db.fetchrow(
        "SELECT id, address, provider FROM email_accounts WHERE tenant_id = $1 AND id = $2",
        tenant_id,
        data["account_id"],
    )
    if acc is None:
        raise Forbidden("Sending account does not belong to this workspace.", code="mailbox_forbidden")

    # Retrieve context strictly from the SAME workspace (`include_shared=False`).
    bundle = await intel_service.assemble_context(tenant_id, data["subject"], limit=3, include_shared=False)
    context_titles = [s["title"] for s in bundle["sources"]]

    if data.get("body_text"):
        reply_subject = data["subject"]
        body_text = data["body_text"]
    else:
        reply_subject, body_text = classifier.compose_grounded_draft(
            subject=data["subject"],
            sender=data["recipient"].split("@")[0],
            tone=data["tone"],
            workspace_kind=kind,
            account_address=acc["address"],
            context_titles=context_titles,
            custom_note=data.get("custom_note", ""),
        )
    idemp = data.get("idempotency_key") or f"draft-{uuid4().hex[:16]}"
    try:
        row = await db.fetchrow(
            """
            INSERT INTO email_drafts (
                tenant_id, account_id, thread_id, tone, recipient, subject,
                body_text, idempotency_key, status, created_by
            )
            VALUES ($1, $2, $3, $4, $5, $6, $7, $8, 'draft', $9)
            RETURNING *
            """,
            tenant_id,
            acc["id"],
            data.get("thread_id"),
            data["tone"],
            data["recipient"].strip(),
            reply_subject,
            body_text,
            idemp,
            user_id,
        )
    except UniqueViolationError:
        existing = await db.fetchrow(
            "SELECT * FROM email_drafts WHERE tenant_id = $1 AND account_id = $2 AND idempotency_key = $3",
            tenant_id,
            acc["id"],
            idemp,
        )
        return {**dict(existing), "sending_account": acc["address"], "sending_provider": acc["provider"]}
    except ForeignKeyViolationError as exc:
        raise BadRequest("Referenced thread does not belong to this workspace.") from exc
    return {**dict(row), "sending_account": acc["address"], "sending_provider": acc["provider"]}


async def update_draft(tenant_id: UUID, draft_id: UUID, patch: dict[str, Any]) -> dict[str, Any]:
    sets, args = [], [tenant_id, draft_id]
    for col in ("subject", "body_text", "tone"):
        if col in patch and patch[col] is not None:
            args.append(patch[col])
            sets.append(f"{col} = ${len(args)}")
    if not sets:
        row = await db.fetchrow("SELECT * FROM email_drafts WHERE tenant_id = $1 AND id = $2", tenant_id, draft_id)
    else:
        row = await db.fetchrow(
            f"UPDATE email_drafts SET {', '.join(sets)} WHERE tenant_id = $1 AND id = $2 RETURNING *",
            *args,
        )
    if row is None:
        raise NotFound("Draft not found in this workspace.")
    return dict(row)


async def list_drafts(tenant_id: UUID) -> list[dict[str, Any]]:
    rows = await db.fetch(
        """
        SELECT d.*, a.address AS sending_account, a.provider AS sending_provider,
               ap.status AS approval_status
        FROM email_drafts d
        JOIN email_accounts a ON a.tenant_id = d.tenant_id AND a.id = d.account_id
        LEFT JOIN approvals ap ON ap.tenant_id = d.tenant_id AND ap.id = d.approval_id
        WHERE d.tenant_id = $1
        ORDER BY d.created_at DESC
        LIMIT 100
        """,
        tenant_id,
    )
    return [dict(r) for r in rows]


async def submit_draft_for_approval(tenant_id: UUID, user_id: UUID, draft_id: UUID) -> dict[str, Any]:
    """Create a pending CAS approval in existing `approvals` showing exact sending account."""
    draft = await db.fetchrow(
        """
        SELECT d.*, a.address AS sending_account, a.provider AS sending_provider
        FROM email_drafts d
        JOIN email_accounts a ON a.tenant_id = d.tenant_id AND a.id = d.account_id
        WHERE d.tenant_id = $1 AND d.id = $2
        """,
        tenant_id,
        draft_id,
    )
    if draft is None:
        raise NotFound("Draft not found.")
    if draft["approval_id"] is not None:
        return dict(draft)
    apr = await connector_approvals.create_approval(
        tenant_id,
        kind="connector_write",
        title=f"Send email via {draft['sending_account']}: {draft['subject'][:120]}",
        summary=f"To: {draft['recipient']} | Account: {draft['sending_account']} ({draft['sending_provider']})",
        payload={
            "toolkit": draft["sending_provider"],
            "tool": "email.send",
            "draft_id": str(draft["id"]),
            "sending_account": draft["sending_account"],
            "recipient": draft["recipient"],
            "subject": draft["subject"],
        },
    )
    updated = await db.fetchrow(
        "UPDATE email_drafts SET status = 'pending_approval', approval_id = $3 "
        "WHERE tenant_id = $1 AND id = $2 RETURNING *",
        tenant_id,
        draft_id,
        UUID(apr["id"]),
    )
    await log_activity(
        tenant_id,
        actor_type="user",
        actor_id=user_id,
        action="email.draft.submitted_for_approval",
        entity_type="email_draft",
        entity_id=draft_id,
        details={"sending_account": draft["sending_account"], "approval_id": apr["id"]},
    )
    return {**dict(updated), "sending_account": draft["sending_account"], "approval_id": apr["id"]}


async def send_draft(tenant_id: UUID, user_id: UUID, draft_id: UUID) -> dict[str, Any]:
    """Enforce server-side founder approval and idempotency before sending any email."""
    draft = await db.fetchrow(
        """
        SELECT d.*, a.address AS sending_account, a.provider AS sending_provider,
               a.oauth_secret_key AS sending_secret_key
        FROM email_drafts d
        JOIN email_accounts a ON a.tenant_id = d.tenant_id AND a.id = d.account_id
        WHERE d.tenant_id = $1 AND d.id = $2
        """,
        tenant_id,
        draft_id,
    )
    if draft is None:
        raise NotFound("Draft not found in this workspace.")
    if draft["status"] == "sent":
        return {**{k: v for k, v in dict(draft).items() if k != "sending_secret_key"}, "duplicate_prevented": True}
    if draft["approval_id"] is None:
        raise Forbidden(
            "Explicit founder approval is required before sending any email.",
            code="founder_approval_required",
        )
    apr_status = await db.fetchval(
        "SELECT status FROM approvals WHERE tenant_id = $1 AND id = $2",
        tenant_id,
        draft["approval_id"],
    )
    if apr_status not in ("approved", "executed"):
        raise Forbidden(
            f"Approval not granted (status: {apr_status}).",
            code="founder_approval_required",
        )

    # Real Gmail/Outlook sending uses the encrypted OAuth token bundle and `providers.send_remote_message`.
    # Never fabricate a sent message ID or mark a draft sent without a real provider response.
    transport_name = "local_test_simulator"
    if draft["sending_provider"] in ("gmail", "outlook"):
        prov = draft["sending_provider"]
        has_live_config = bool(providers.oauth_client_config(prov) or providers._TRANSPORT_OVERRIDE is not None)
        if not has_live_config or not draft["sending_secret_key"]:
            return {
                **{k: v for k, v in dict(draft).items() if k != "sending_secret_key"},
                "sent": False,
                "status": "approved",
                "provider_status": "blocked_unconfigured",
                "message": "Approved, but live OAuth provider credentials or stored tokens are not configured.",
            }
        try:
            remote_res = await providers.send_remote_message(
                tenant_id,
                draft["sending_secret_key"],
                prov,
                sender=draft["sending_account"],
                recipient=draft["recipient"],
                subject=draft["subject"],
                body_text=draft["body_text"],
                idempotency_key=draft.get("idempotency_key") or str(draft_id),
            )
            msg_id = remote_res["provider_message_id"]
            transport_name = remote_res["transport"]
        except providers.EmailTransportError as exc:
            return {
                **{k: v for k, v in dict(draft).items() if k != "sending_secret_key"},
                "sent": False,
                "status": "approved",
                "provider_status": exc.code,
                "message": str(exc),
            }
    else:
        msg_id = f"local_sim_{uuid4().hex[:12]}"
    updated = await db.fetchrow(
        """
        UPDATE email_drafts
        SET status = 'sent', sent_at = now(), provider_message_id = $3
        WHERE tenant_id = $1 AND id = $2
        RETURNING *
        """,
        tenant_id,
        draft_id,
        msg_id,
    )
    if draft["thread_id"] is not None:
        await db.execute(
            """
            INSERT INTO email_messages (
                tenant_id, account_id, thread_id, provider_message_id, direction,
                sender, recipients, subject, body_text
            )
            VALUES ($1, $2, $3, $4, 'outbound', $5, $6, $7, $8)
            """,
            tenant_id,
            draft["account_id"],
            draft["thread_id"],
            msg_id,
            draft["sending_account"],
            [draft["recipient"]],
            draft["subject"],
            draft["body_text"],
        )
        await db.execute(
            "UPDATE email_threads SET status = 'replied' WHERE tenant_id = $1 AND id = $2",
            tenant_id,
            draft["thread_id"],
        )
    await log_activity(
        tenant_id,
        actor_type="user",
        actor_id=user_id,
        action="email.draft.sent",
        entity_type="email_draft",
        entity_id=draft_id,
        details={
            "sending_account": draft["sending_account"],
            "provider": draft["sending_provider"],
            "transport": transport_name,
        },
    )
    return {
        **dict(updated),
        "sent": True,
        "sending_account": draft["sending_account"],
        "transport": transport_name,
    }


async def create_followup(tenant_id: UUID, data: dict[str, Any]) -> dict[str, Any]:
    try:
        row = await db.fetchrow(
            """
            INSERT INTO email_followups (tenant_id, account_id, thread_id, promised_action, due_date)
            VALUES ($1, $2, $3, $4, $5)
            RETURNING *
            """,
            tenant_id,
            data["account_id"],
            data["thread_id"],
            data["promised_action"].strip(),
            data["due_date"],
        )
    except ForeignKeyViolationError as exc:
        raise BadRequest("Referenced email account or thread not found in this workspace.") from exc
    return dict(row)


async def list_followups(tenant_id: UUID) -> list[dict[str, Any]]:
    rows = await db.fetch(
        """
        SELECT f.*, t.subject AS thread_subject, a.address AS account_address
        FROM email_followups f
        JOIN email_threads t ON t.tenant_id = f.tenant_id AND t.id = f.thread_id
        JOIN email_accounts a ON a.tenant_id = f.tenant_id AND a.id = f.account_id
        WHERE f.tenant_id = $1
        ORDER BY f.due_date ASC
        LIMIT 100
        """,
        tenant_id,
    )
    return [dict(r) for r in rows]


async def update_followup(tenant_id: UUID, followup_id: UUID, status: str) -> dict[str, Any]:
    row = await db.fetchrow(
        "UPDATE email_followups SET status = $3 WHERE tenant_id = $1 AND id = $2 RETURNING *",
        tenant_id,
        followup_id,
        status,
    )
    if row is None:
        raise NotFound("Follow-up not found.")
    return dict(row)


async def escalate_enquiry_to_growth(tenant_id: UUID, user_id: UUID, thread_id: UUID) -> dict[str, Any]:
    """Cross-department Workflow B: company email enquiry -> qualified Growth pipeline lead."""
    kind = await _tenant_kind(tenant_id)
    if kind != "company":
        raise Forbidden("Only company workspace enquiries can be escalated to the Growth pipeline.")
    thread = await db.fetchrow(
        "SELECT * FROM email_threads WHERE tenant_id = $1 AND id = $2",
        tenant_id,
        thread_id,
    )
    if thread is None:
        raise NotFound("Email thread not found.")
    if thread["is_phishing_suspect"]:
        raise Forbidden("Suspicious/phishing threads cannot be escalated to the sales pipeline.")
    row = await db.fetchrow(
        """
        INSERT INTO growth_pipeline_items (
            tenant_id, public_id, stage, title, evidence_summary, source_url,
            confidence, recommended_next_action
        )
        VALUES ($1, $2, 'qualified_lead', $3, $4, $5, 'medium', 'Qualify scope and draft proposal reply')
        RETURNING *
        """,
        tenant_id,
        new_public_id("pip"),
        f"Enquiry: {thread['subject'][:180]}",
        f"Inbound email thread {thread['provider_thread_id']}: {thread['summary']}",
        f"email-thread:{thread['id']}",
    )
    await log_activity(
        tenant_id,
        actor_type="user",
        actor_id=user_id,
        action="email.enquiry.escalated",
        entity_type="pipeline_item",
        entity_id=row["id"],
        details={"thread_id": str(thread_id)},
    )
    return dict(row)
