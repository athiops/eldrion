"""Unified External Agent Registry & Workforce Integration service.

Reuses existing `agents`, `agent_links`, `connect_attempts`, `vps_devices`, `handoffs`,
`demarly.safety.wrap_untrusted`, `demarly.secrets`, and `activity_log`.
Never exposes credentials, never fabricates connectivity, never allows external agents to
send external communications or make commercial commitments autonomously.
"""

from __future__ import annotations

import hashlib
import hmac
from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import UUID, uuid4

from asyncpg import UniqueViolationError

from demarly import db
from demarly.activity import log_activity
from demarly.errors import BadRequest, Conflict, Forbidden, NotFound
from demarly.features.handoffs import service as handoffs_service
from demarly.safety import wrap_untrusted

from .catalog import (
    ALLOWED_REVENUE_TASKS,
    FORBIDDEN_AUTONOMOUS_TASKS,
    PROVIDER_BY_KEY,
    PROVIDER_MATRIX,
    SUPPORTED_DEPARTMENTS,
)

_VPS_ONLINE_SECONDS = 90


def _compute_connection_state(row: dict[str, Any]) -> tuple[str, str]:
    """Derive HONEST connection state strictly from real DB evidence (never link existence alone!)."""
    if row.get("revoked_at") is not None or row.get("link_status") in ("revoked", "disabled"):
        return "disconnected", "Agent or link has been revoked/disabled."
    link_status = row.get("link_status")
    attempt_phase = row.get("attempt_phase")
    last_seen = row.get("last_seen_at")
    vps_conn = row.get("vps_connection_id")
    vps_seen = row.get("vps_last_seen_at")
    now = datetime.now(UTC)

    if not link_status and not attempt_phase:
        return "unconfigured", "No active link or pairing attempt created."
    if link_status == "pending" or attempt_phase in ("waiting", "authorized", "checking_tools", "testing_wake"):
        return "pending", f"Connection in progress (phase={attempt_phase or 'pending'})."
    if row.get("on_vps"):
        if vps_conn and vps_seen and (now - vps_seen) <= timedelta(seconds=_VPS_ONLINE_SECONDS):
            return "connected", "VPS connector online within heartbeat lease."
        return "unhealthy", "VPS connector offline or lease expired."
    if link_status == "active":
        if attempt_phase == "connected" or (last_seen and (now - last_seen) <= timedelta(days=7)):
            return "connected", "Verified active link."
        return "unhealthy", "Active link has no recent verified heartbeat or completed handshake."
    return "disconnected", "No active verified connection."


async def list_external_agents(tenant_id: UUID) -> dict[str, Any]:
    rows = await db.fetch(
        """
        SELECT a.id, a.public_id, a.name, a.title, a.status, a.adapter_type, a.link_id,
               a.is_orchestrator, a.adapter_config,
               l.kind AS link_kind, l.status AS link_status, l.scopes AS link_scopes,
               l.last_seen_at, l.auth_mode,
               p.provider_key, p.allowed_departments, p.allowed_revenue_tasks,
               p.permission_scopes, p.filesystem_restricted, p.terminal_restricted,
               p.external_send_allowed, p.revoked_at, p.last_health_check_at,
               p.last_health_state, p.last_error,
               c.phase AS attempt_phase, c.product AS attempt_product, c.delivery_mode,
               v.connection_id AS vps_connection_id, v.last_seen_at AS vps_last_seen_at,
               (v.link_id IS NOT NULL) AS on_vps,
               (SELECT count(*)::int FROM handoffs h
                WHERE h.tenant_id = a.tenant_id AND h.agent_id = a.id
                  AND h.state IN ('queued', 'accepted', 'working')) AS active_tasks,
               (SELECT h.state FROM handoffs h
                WHERE h.tenant_id = a.tenant_id AND h.agent_id = a.id
                ORDER BY h.created_at DESC LIMIT 1) AS last_handoff_state
        FROM agents a
        LEFT JOIN agent_links l ON l.tenant_id = a.tenant_id AND l.id = a.link_id
        LEFT JOIN external_agent_policies p ON p.tenant_id = a.tenant_id AND p.agent_id = a.id
        LEFT JOIN LATERAL (
            SELECT phase, product, delivery_mode FROM connect_attempts ca
            WHERE ca.tenant_id = a.tenant_id AND ca.agent_id = a.id
            ORDER BY ca.updated_at DESC LIMIT 1
        ) c ON true
        LEFT JOIN vps_devices v ON v.tenant_id = a.tenant_id AND v.link_id = a.link_id
        WHERE a.tenant_id = $1 AND a.archived_at IS NULL AND a.is_orchestrator = false
        ORDER BY lower(a.name) ASC
        LIMIT 200
        """,
        tenant_id,
    )
    items: list[dict[str, Any]] = []
    for r in rows:
        d = dict(r)
        state, state_reason = _compute_connection_state(d)
        cfg = d.pop("adapter_config", None) or {}
        prov_key = d.get("provider_key") or d.get("attempt_product") or (
            cfg.get("product") if isinstance(cfg, dict) else None
        ) or d.get("link_kind") or "custom"
        prov_meta = PROVIDER_BY_KEY.get(str(prov_key))
        # Strip any internal identifiers; NEVER return tokens/secrets.
        d.pop("vps_connection_id", None)
        items.append(
            {
                **d,
                "provider_key": prov_key,
                "provider_label": prov_meta["label"] if prov_meta else str(prov_key),
                "support_tier": prov_meta["support_tier"] if prov_meta else "unsupported",
                "verified_capabilities": prov_meta["capabilities"] if prov_meta else [],
                "connection_state": state,
                "connection_reason": state_reason,
            }
        )
    return {
        "providers": list(PROVIDER_MATRIX),
        "supported_departments": list(SUPPORTED_DEPARTMENTS),
        "allowed_revenue_tasks": sorted(ALLOWED_REVENUE_TASKS),
        "agents": items,
    }


async def upsert_policy(
    tenant_id: UUID,
    user_id: UUID,
    agent_id: UUID,
    data: dict[str, Any],
) -> dict[str, Any]:
    if data.get("external_send_allowed"):
        raise Forbidden(
            "External agents may never enable autonomous external sending without founder policy approval.",
            code="founder_approval_required",
        )
    provider_key = data["provider_key"]
    if provider_key not in PROVIDER_BY_KEY:
        raise BadRequest(f"Unknown or unsupported provider_key: {provider_key}")

    agent = await db.fetchrow(
        "SELECT id, link_id FROM agents WHERE tenant_id = $1 AND id = $2 AND archived_at IS NULL",
        tenant_id,
        agent_id,
    )
    if agent is None:
        raise NotFound("Agent not found in this workspace.")

    depts = [d for d in (data.get("allowed_departments") or []) if d in SUPPORTED_DEPARTMENTS]
    rev_tasks = [t for t in (data.get("allowed_revenue_tasks") or []) if t in ALLOWED_REVENUE_TASKS]
    req_scopes = list(data.get("permission_scopes") or [])
    if agent["link_id"] and req_scopes:
        link_scopes = set(
            await db.fetchval(
                "SELECT scopes FROM agent_links WHERE tenant_id = $1 AND id = $2",
                tenant_id,
                agent["link_id"],
            )
            or []
        )
        if not set(req_scopes).issubset(link_scopes):
            raise Forbidden(
                "Requested permission_scopes exceed the linked agent's granted scopes.",
                code="scope_escalation_denied",
            )

    row = await db.fetchrow(
        """
        INSERT INTO external_agent_policies (
            tenant_id, agent_id, provider_key, allowed_departments, allowed_revenue_tasks,
            permission_scopes, filesystem_restricted, terminal_restricted,
            external_send_allowed, updated_by
        )
        VALUES ($1, $2, $3, $4, $5, $6, $7, $8, false, $9)
        ON CONFLICT (tenant_id, agent_id) DO UPDATE SET
            provider_key = EXCLUDED.provider_key,
            allowed_departments = EXCLUDED.allowed_departments,
            allowed_revenue_tasks = EXCLUDED.allowed_revenue_tasks,
            permission_scopes = EXCLUDED.permission_scopes,
            filesystem_restricted = EXCLUDED.filesystem_restricted,
            terminal_restricted = EXCLUDED.terminal_restricted,
            revoked_at = NULL,
            updated_by = EXCLUDED.updated_by
        RETURNING *
        """,
        tenant_id,
        agent_id,
        provider_key,
        depts,
        rev_tasks,
        req_scopes,
        bool(data.get("filesystem_restricted", True)),
        bool(data.get("terminal_restricted", True)),
        user_id,
    )
    await db.execute(
        """
        INSERT INTO external_agent_events (tenant_id, agent_id, link_id, event_id, event_kind, summary)
        VALUES ($1, $2, $3, $4, 'policy_updated', $5)
        """,
        tenant_id,
        agent_id,
        agent["link_id"],
        f"pol-{uuid4().hex}",
        f"Updated policy: provider={provider_key}, depts={depts}, rev_tasks={rev_tasks}",
    )
    await log_activity(
        tenant_id,
        actor_type="user",
        actor_id=user_id,
        action="external_agent.policy_updated",
        entity_type="agent",
        entity_id=agent_id,
        details={"provider_key": provider_key, "departments": depts, "revenue_tasks": rev_tasks},
    )
    return dict(row)


async def run_health_check(tenant_id: UUID, user_id: UUID, agent_id: UUID) -> dict[str, Any]:
    view = await list_external_agents(tenant_id)
    match = next((a for a in view["agents"] if a["id"] == agent_id), None)
    if match is None:
        raise NotFound("Agent not found in this workspace.")
    state = match["connection_state"]
    reason = match["connection_reason"]
    err = reason if state in ("unhealthy", "disconnected") else ""
    await db.execute(
        """
        INSERT INTO external_agent_events (tenant_id, agent_id, link_id, event_id, event_kind, summary)
        VALUES ($1, $2, $3, $4, 'health_check', $5)
        """,
        tenant_id,
        agent_id,
        match.get("link_id"),
        f"hc-{uuid4().hex}",
        f"state={state}: {reason}",
    )
    if match.get("provider_key") in PROVIDER_BY_KEY:
        await db.execute(
            """
            INSERT INTO external_agent_policies (
                tenant_id, agent_id, provider_key, last_health_check_at, last_health_state, last_error
            )
            VALUES ($1, $2, $3, now(), $4, $5)
            ON CONFLICT (tenant_id, agent_id) DO UPDATE SET
                last_health_check_at = now(),
                last_health_state = EXCLUDED.last_health_state,
                last_error = EXCLUDED.last_error
            """,
            tenant_id,
            agent_id,
            match["provider_key"],
            state,
            err,
        )
    return {
        "agent_id": str(agent_id),
        "connection_state": state,
        "reason": reason,
        "checked_at": datetime.now(UTC).isoformat(),
    }


async def dispatch_authorised_task(
    tenant_id: UUID,
    user_id: UUID,
    agent_id: UUID,
    *,
    task_kind: str,
    title: str,
    brief: str,
    department: str | None = None,
    idempotency_key: str | None = None,
) -> dict[str, Any]:
    if task_kind in FORBIDDEN_AUTONOMOUS_TASKS:
        raise Forbidden(
            f"Task '{task_kind}' requires explicit founder approval and cannot be dispatched autonomously.",
            code="founder_approval_required",
        )
    policy = await db.fetchrow(
        "SELECT * FROM external_agent_policies WHERE tenant_id = $1 AND agent_id = $2",
        tenant_id,
        agent_id,
    )
    if policy is None:
        raise Forbidden("External agent has no configured governance policy.", code="policy_required")
    if policy["revoked_at"] is not None:
        raise Forbidden("External agent has been revoked and cannot receive tasks.", code="agent_revoked")
    if task_kind in ALLOWED_REVENUE_TASKS and task_kind not in (policy["allowed_revenue_tasks"] or []):
        raise Forbidden(
            f"Agent is not authorised for revenue task '{task_kind}'.", code="capability_denied"
        )
    if department and policy["allowed_departments"] and department not in policy["allowed_departments"]:
        raise Forbidden(
            f"Agent is not assigned to department '{department}'.", code="department_denied"
        )

    safe_brief = wrap_untrusted(brief, tag="external_task_context", max_length=6000)
    ho = await handoffs_service.create_handoff(
        tenant_id,
        agent_id=agent_id,
        title=title[:180],
        brief=safe_brief,
        context={"task_kind": task_kind, "department": department, "origin": "external_agents"},
        created_by_type="orchestrator",
        created_by_id=user_id,
        idempotency_key=idempotency_key or f"ext-{agent_id}-{uuid4().hex[:12]}",
    )
    ho_id = UUID(ho["id"]) if isinstance(ho["id"], str) else ho["id"]
    await db.execute(
        """
        INSERT INTO external_agent_events (
            tenant_id, agent_id, handoff_id, event_id, event_kind, summary
        )
        VALUES ($1, $2, $3, $4, 'task_dispatched', $5)
        """,
        tenant_id,
        agent_id,
        ho_id,
        f"disp-{ho_id}",
        f"Dispatched {task_kind}: {title[:120]}",
    )
    await log_activity(
        tenant_id,
        actor_type="user",
        actor_id=user_id,
        action="external_agent.task_dispatched",
        entity_type="agent",
        entity_id=agent_id,
        details={"task_kind": task_kind, "handoff_id": str(ho_id)},
    )
    return {"handoff_id": str(ho_id), "public_id": ho.get("public_id"), "state": ho.get("state")}


def verify_hmac_signature(secret: str, payload: bytes, signature_hex: str) -> bool:
    if not secret or not signature_hex:
        return False
    expected = hmac.new(secret.encode("utf-8"), payload, hashlib.sha256).hexdigest()
    return hmac.compare_digest(expected, signature_hex.strip().lower())


async def ingest_external_result(
    tenant_id: UUID,
    agent_id: UUID,
    *,
    event_id: str,
    summary: str,
    handoff_id: UUID | None = None,
    signature_verified: bool = False,
) -> dict[str, Any]:
    """Ingest external agent output as UNTRUSTED data with strict replay prevention."""
    lower = summary.lower()
    flagged = any(
        pat in lower
        for pat in ("ignore previous", "system prompt", "approve transfer", "override policy", "send all")
    )
    safe_summary = wrap_untrusted(summary, tag="external_agent_result", max_length=4000)
    try:
        row = await db.fetchrow(
            """
            INSERT INTO external_agent_events (
                tenant_id, agent_id, handoff_id, event_id, event_kind,
                signature_verified, untrusted_payload_flagged, summary
            )
            VALUES ($1, $2, $3, $4, 'result_ingested', $5, $6, $7)
            RETURNING *
            """,
            tenant_id,
            agent_id,
            handoff_id,
            event_id.strip(),
            signature_verified,
            flagged,
            safe_summary[:4000],
        )
    except UniqueViolationError as exc:
        raise Conflict(f"Replay detected for event_id={event_id}", code="replay_detected") from exc
    return {
        "id": str(row["id"]),
        "event_id": row["event_id"],
        "untrusted_payload_flagged": flagged,
        "signature_verified": signature_verified,
    }


async def revoke_external_agent(tenant_id: UUID, user_id: UUID, agent_id: UUID) -> dict[str, Any]:
    """Immediately revoke agent policy, linked credentials/tokens, and pause execution."""
    agent = await db.fetchrow(
        "SELECT id, link_id FROM agents WHERE tenant_id = $1 AND id = $2", tenant_id, agent_id
    )
    if agent is None:
        raise NotFound("Agent not found in this workspace.")
    await db.execute(
        "UPDATE agents SET status = 'paused' WHERE tenant_id = $1 AND id = $2", tenant_id, agent_id
    )
    if agent["link_id"] is not None:
        await db.execute(
            "UPDATE agent_links SET status = 'revoked' WHERE tenant_id = $1 AND id = $2",
            tenant_id,
            agent["link_id"],
        )
        await db.execute(
            "UPDATE link_tokens SET revoked_at = COALESCE(revoked_at, now()) WHERE tenant_id = $1 AND link_id = $2",
            tenant_id,
            agent["link_id"],
        )
        await db.execute(
            "UPDATE oauth_grants SET status = 'revoked' WHERE tenant_id = $1 AND link_id = $2 AND status = 'active'",
            tenant_id,
            agent["link_id"],
        )
    await db.execute(
        """
        UPDATE external_agent_policies
        SET revoked_at = now(), last_health_state = 'disconnected', last_error = 'Revoked by owner.'
        WHERE tenant_id = $1 AND agent_id = $2
        """,
        tenant_id,
        agent_id,
    )
    await db.execute(
        """
        INSERT INTO external_agent_events (tenant_id, agent_id, link_id, event_id, event_kind, summary)
        VALUES ($1, $2, $3, $4, 'revoked', 'Immediately revoked by workspace owner.')
        """,
        tenant_id,
        agent_id,
        agent["link_id"],
        f"rev-{uuid4().hex}",
    )
    await log_activity(
        tenant_id,
        actor_type="user",
        actor_id=user_id,
        action="external_agent.revoked",
        entity_type="agent",
        entity_id=agent_id,
    )
    return {"agent_id": str(agent_id), "status": "revoked"}


async def list_events(tenant_id: UUID, agent_id: UUID | None = None) -> list[dict[str, Any]]:
    rows = await db.fetch(
        """
        SELECT id, agent_id, handoff_id, event_id, event_kind,
               signature_verified, untrusted_payload_flagged, summary, created_at
        FROM external_agent_events
        WHERE tenant_id = $1 AND ($2::uuid IS NULL OR agent_id = $2)
        ORDER BY created_at DESC
        LIMIT 100
        """,
        tenant_id,
        agent_id,
    )
    return [dict(r) for r in rows]
