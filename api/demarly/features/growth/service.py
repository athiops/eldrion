"""Business logic for Eldrion Growth, Market Intelligence & Revenue Pipeline.

Reuses existing `agents`, `dept_departments`, `dept_agent_assignments`, `exec_executives`,
`exec_decisions` (mandatory founder approval for `external_comms`), and `activity_log`.
Never fabricates companies, contacts, budgets, sales, payments, or revenue.
"""

from __future__ import annotations

import hashlib
from datetime import UTC, date, datetime, timedelta
from typing import Any
from urllib.parse import urlsplit
from uuid import UUID

from asyncpg import CheckViolationError, ForeignKeyViolationError, UniqueViolationError

from demarly import db
from demarly.activity import log_activity
from demarly.errors import BadRequest, Conflict, Forbidden, NotFound
from demarly.features.executives import service as exec_service
from demarly.ids import new_public_id

from .catalog import GROWTH_SPECIALISTS

STALE_DAYS = 90


def _normalize_domain(website: str) -> str:
    raw = (website or "").strip().lower()
    if not raw:
        return ""
    if "://" not in raw:
        raw = f"https://{raw}"
    host = (urlsplit(raw).hostname or "").strip().lower()
    if host.startswith("www."):
        host = host[4:]
    return host


def _subject_hash(subject: str) -> str:
    norm = " ".join(subject.strip().lower().split())
    return hashlib.sha256(norm.encode("utf-8")).hexdigest()[:32]


async def bootstrap_growth_workforce(tenant_id: UUID, user_id: UUID) -> list[dict[str, Any]]:
    """Idempotently create the 6 Growth specialists under existing CMO & CRO departments."""
    await exec_service.ensure_executive_office(tenant_id, user_id)
    depts = {d["slug"]: d["id"] for d in await exec_service.list_departments(tenant_id, user_id)}
    created_or_existing: list[dict[str, Any]] = []

    for spec in GROWTH_SPECIALISTS:
        dept_id = depts.get(spec["dept_slug"])
        if dept_id is None:
            continue
        agent_id = await db.fetchval(
            "SELECT id FROM agents WHERE tenant_id = $1 AND lower(name) = lower($2) AND archived_at IS NULL LIMIT 1",
            tenant_id,
            spec["name"],
        )
        if agent_id is None:
            agent_id = await db.fetchval(
                """
                INSERT INTO agents (tenant_id, public_id, name, title, capabilities, adapter_type, status)
                VALUES ($1, $2, $3, $4, $5, 'mailbox', 'offline')
                RETURNING id
                """,
                tenant_id,
                new_public_id("agt"),
                spec["name"],
                spec["title"],
                spec["capabilities"],
            )
        await exec_service.assign_agent_to_department(
            tenant_id,
            user_id,
            dept_id,
            agent_id=agent_id,
            role_label=spec["role_label"],
            allowed_scopes=list(spec["allowed_scopes"]),
        )
        created_or_existing.append(
            {
                "agent_id": str(agent_id),
                "name": spec["name"],
                "department_slug": spec["dept_slug"],
                "role_label": spec["role_label"],
            }
        )
    return created_or_existing


async def list_markets(tenant_id: UUID) -> list[dict[str, Any]]:
    await exec_service._require_company_tenant(tenant_id)
    return [
        dict(r)
        for r in await db.fetch(
            "SELECT * FROM growth_markets WHERE tenant_id = $1 ORDER BY created_at DESC LIMIT 100",
            tenant_id,
        )
    ]


async def create_market(tenant_id: UUID, user_id: UUID, data: dict[str, Any]) -> dict[str, Any]:
    await exec_service._require_company_tenant(tenant_id)
    verified_at = datetime.now(UTC) if data.get("data_provenance") == "verified" and data.get("source_url") else None
    row = await db.fetchrow(
        """
        INSERT INTO growth_markets (
            tenant_id, name, industry, geography, demand_summary, addressable_market_usd,
            methodology, data_provenance, source_url, verified_at, created_by
        )
        VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10, $11)
        RETURNING *
        """,
        tenant_id,
        data["name"].strip(),
        data["industry"].strip(),
        data["geography"],
        data.get("demand_summary", ""),
        data.get("addressable_market_usd"),
        data.get("methodology", ""),
        data["data_provenance"],
        data.get("source_url", ""),
        verified_at,
        user_id,
    )
    return dict(row)


async def list_competitors(tenant_id: UUID) -> list[dict[str, Any]]:
    await exec_service._require_company_tenant(tenant_id)
    return [
        dict(r)
        for r in await db.fetch(
            "SELECT * FROM growth_competitors WHERE tenant_id = $1 ORDER BY created_at DESC LIMIT 100",
            tenant_id,
        )
    ]


async def create_competitor(tenant_id: UUID, data: dict[str, Any]) -> dict[str, Any]:
    await exec_service._require_company_tenant(tenant_id)
    verified_at = datetime.now(UTC) if data.get("source_url") else None
    row = await db.fetchrow(
        """
        INSERT INTO growth_competitors (
            tenant_id, name, website, positioning, pricing_notes, strengths,
            market_gaps, differentiation_opportunity, source_url, data_provenance, verified_at
        )
        VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10, $11)
        RETURNING *
        """,
        tenant_id,
        data["name"].strip(),
        data.get("website", ""),
        data.get("positioning", ""),
        data.get("pricing_notes", ""),
        data.get("strengths", ""),
        data.get("market_gaps", ""),
        data.get("differentiation_opportunity", ""),
        data.get("source_url", ""),
        data["data_provenance"],
        verified_at,
    )
    return dict(row)


async def list_companies(tenant_id: UUID) -> list[dict[str, Any]]:
    await exec_service._require_company_tenant(tenant_id)
    return [
        dict(r)
        for r in await db.fetch(
            "SELECT * FROM growth_companies WHERE tenant_id = $1 ORDER BY created_at DESC LIMIT 200",
            tenant_id,
        )
    ]


async def create_company(tenant_id: UUID, user_id: UUID, data: dict[str, Any]) -> dict[str, Any]:
    await exec_service._require_company_tenant(tenant_id)
    domain = _normalize_domain(data.get("website", ""))
    verified_at = datetime.now(UTC) if data.get("source_url") else None
    try:
        row = await db.fetchrow(
            """
            INSERT INTO growth_companies (
                tenant_id, name, website, normalized_domain, industry, country, location,
                company_size, icp_fit_notes, source_url, data_provenance, confidence, last_verified_at
            )
            VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10, $11, $12, $13)
            RETURNING *
            """,
            tenant_id,
            data["name"].strip(),
            data.get("website", ""),
            domain,
            data.get("industry", ""),
            data.get("country", ""),
            data.get("location", ""),
            data.get("company_size", ""),
            data.get("icp_fit_notes", ""),
            data.get("source_url", ""),
            data["data_provenance"],
            data["confidence"],
            verified_at,
        )
    except UniqueViolationError as exc:
        raise Conflict(f"Duplicate company domain already exists: {domain}", code="duplicate_company") from exc
    await log_activity(
        tenant_id,
        actor_type="user",
        actor_id=user_id,
        action="growth.company.created",
        entity_type="growth_company",
        entity_id=row["id"],
        details={"name": row["name"], "domain": domain},
    )
    return dict(row)


async def list_contacts(tenant_id: UUID) -> list[dict[str, Any]]:
    await exec_service._require_company_tenant(tenant_id)
    stale_cutoff = datetime.now(UTC) - timedelta(days=STALE_DAYS)
    rows = await db.fetch(
        """
        SELECT c.*, co.name AS company_name,
               (c.last_verified_at IS NULL OR c.last_verified_at < $2) AS is_stale
        FROM growth_contacts c
        JOIN growth_companies co ON co.tenant_id = c.tenant_id AND co.id = c.company_id
        WHERE c.tenant_id = $1
        ORDER BY c.created_at DESC
        LIMIT 200
        """,
        tenant_id,
        stale_cutoff,
    )
    return [dict(r) for r in rows]


async def create_contact(tenant_id: UUID, data: dict[str, Any]) -> dict[str, Any]:
    await exec_service._require_company_tenant(tenant_id)
    verified_at = datetime.now(UTC) if data.get("verification_status") == "verified" else None
    try:
        row = await db.fetchrow(
            """
            INSERT INTO growth_contacts (
                tenant_id, company_id, full_name, role_title, email,
                is_decision_maker, source_url, verification_status, last_verified_at
            )
            VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9)
            RETURNING *
            """,
            tenant_id,
            data["company_id"],
            data["full_name"].strip(),
            data.get("role_title", ""),
            data.get("email", "").strip(),
            bool(data.get("is_decision_maker", False)),
            data.get("source_url", ""),
            data["verification_status"],
            verified_at,
        )
    except UniqueViolationError as exc:
        raise Conflict("Duplicate contact email for this company.", code="duplicate_contact") from exc
    except ForeignKeyViolationError as exc:
        raise BadRequest("Company not found in this workspace.") from exc
    return dict(row)


async def list_offers(tenant_id: UUID) -> list[dict[str, Any]]:
    await exec_service._require_company_tenant(tenant_id)
    rows = await db.fetch(
        "SELECT * FROM growth_offers WHERE tenant_id = $1 ORDER BY created_at DESC LIMIT 100",
        tenant_id,
    )
    out = []
    for r in rows:
        price = float(r["price_usd"])
        cost = float(r["estimated_cost_usd"])
        hours = float(r["delivery_hours_est"])
        target_m = float(r["target_margin_pct"])
        margin_usd = price - cost
        margin_pct = round((margin_usd / price) * 100.0, 1) if price > 0 else 0.0
        eff_hourly = round(margin_usd / hours, 2) if hours > 0 else None
        out.append(
            {
                **dict(r),
                "gross_margin_usd": round(margin_usd, 2),
                "gross_margin_pct": margin_pct,
                "effective_hourly_rate_usd": eff_hourly,
                "below_target_margin": margin_pct < target_m,
            }
        )
    return out


async def create_offer(tenant_id: UUID, data: dict[str, Any]) -> dict[str, Any]:
    await exec_service._require_company_tenant(tenant_id)
    row = await db.fetchrow(
        """
        INSERT INTO growth_offers (
            tenant_id, name, description, target_segment, billing_model,
            price_usd, estimated_cost_usd, target_margin_pct, delivery_hours_est, evidence_basis
        )
        VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10)
        RETURNING *
        """,
        tenant_id,
        data["name"].strip(),
        data.get("description", ""),
        data.get("target_segment", ""),
        data["billing_model"],
        data["price_usd"],
        data["estimated_cost_usd"],
        data.get("target_margin_pct", 60),
        data.get("delivery_hours_est", 0),
        data.get("evidence_basis", ""),
    )
    price = float(row["price_usd"])
    cost = float(row["estimated_cost_usd"])
    hours = float(row["delivery_hours_est"])
    margin_usd = price - cost
    margin_pct = round((margin_usd / price) * 100.0, 1) if price > 0 else 0.0
    await log_activity(
        tenant_id,
        actor_type="user",
        actor_id=None,
        action="growth.offer.created",
        entity_type="growth_offer",
        entity_id=row["id"],
        details={
            "name": row["name"],
            "price_usd": price,
            "estimated_cost_usd": cost,
            "gross_margin_pct": margin_pct,
        },
    )
    return {
        **dict(row),
        "gross_margin_usd": round(margin_usd, 2),
        "gross_margin_pct": margin_pct,
        "effective_hourly_rate_usd": round(margin_usd / hours, 2) if hours > 0 else None,
        "below_target_margin": margin_pct < float(row["target_margin_pct"]),
    }


async def list_pipeline(
    tenant_id: UUID,
    *,
    stage: str | None = None,
    include_simulated: bool = False,
) -> list[dict[str, Any]]:
    await exec_service._require_company_tenant(tenant_id)
    rows = await db.fetch(
        """
        SELECT p.*, co.name AS company_name, ct.full_name AS contact_name, m.name AS market_name,
               (p.fit_score + p.demand_score + p.budget_score + p.signal_score)::int AS total_score
        FROM growth_pipeline_items p
        LEFT JOIN growth_companies co ON co.tenant_id = p.tenant_id AND co.id = p.company_id
        LEFT JOIN growth_contacts ct ON ct.tenant_id = p.tenant_id AND ct.id = p.contact_id
        LEFT JOIN growth_markets m ON m.tenant_id = p.tenant_id AND m.id = p.market_id
        WHERE p.tenant_id = $1
          AND ($2::text IS NULL OR p.stage = $2)
          AND ($3::boolean OR p.is_simulated = false)
        ORDER BY (p.fit_score + p.demand_score + p.budget_score + p.signal_score) DESC, p.created_at DESC
        LIMIT 200
        """,
        tenant_id,
        stage,
        include_simulated,
    )
    return [dict(r) for r in rows]


async def create_pipeline_item(tenant_id: UUID, user_id: UUID, data: dict[str, Any]) -> dict[str, Any]:
    await exec_service.ensure_executive_office(tenant_id, user_id)
    cro_id = data.get("owner_executive_id") or await db.fetchval(
        "SELECT id FROM exec_executives WHERE tenant_id = $1 AND role_key = 'cro'",
        tenant_id,
    )
    verified_at = datetime.now(UTC) if data.get("evidence_summary") and data.get("source_url") else None
    try:
        row = await db.fetchrow(
            """
            INSERT INTO growth_pipeline_items (
                tenant_id, public_id, stage, title, market_id, company_id, contact_id, offer_id,
                owner_executive_id, fit_score, demand_score, budget_score, signal_score,
                confidence, evidence_summary, source_url, estimated_value_usd, estimated_cost_usd,
                recommended_next_action, follow_up_date, last_verified_at, is_simulated
            )
            VALUES (
                $1, $2, $3, $4, $5, $6, $7, $8, $9, $10, $11, $12, $13,
                $14, $15, $16, $17, $18, $19, $20, $21, $22
            )
            RETURNING *
            """,
            tenant_id,
            new_public_id("pip"),
            data["stage"],
            data["title"].strip(),
            data.get("market_id"),
            data.get("company_id"),
            data.get("contact_id"),
            data.get("offer_id"),
            cro_id,
            data["fit_score"],
            data["demand_score"],
            data["budget_score"],
            data["signal_score"],
            data["confidence"],
            data.get("evidence_summary", ""),
            data.get("source_url", ""),
            data.get("estimated_value_usd"),
            data.get("estimated_cost_usd"),
            data.get("recommended_next_action", ""),
            data.get("follow_up_date"),
            verified_at,
            bool(data.get("is_simulated", False)),
        )
    except CheckViolationError as exc:
        raise BadRequest("Qualified leads and later stages require non-empty evidence_summary.") from exc
    except ForeignKeyViolationError as exc:
        raise BadRequest("Referenced market, company, contact, or offer not found in this workspace.") from exc
    total = row["fit_score"] + row["demand_score"] + row["budget_score"] + row["signal_score"]
    await log_activity(
        tenant_id,
        actor_type="user",
        actor_id=user_id,
        action="growth.pipeline.created",
        entity_type="pipeline_item",
        entity_id=row["id"],
        details={"stage": row["stage"], "score": total},
    )
    return {**dict(row), "total_score": total}


async def update_pipeline_item(
    tenant_id: UUID, user_id: UUID, item_id: UUID, patch: dict[str, Any]
) -> dict[str, Any]:
    await exec_service._require_company_tenant(tenant_id)
    sets, args = [], [tenant_id, item_id]
    allowed = (
        "stage", "fit_score", "demand_score", "budget_score", "signal_score",
        "evidence_summary", "source_url", "estimated_value_usd", "estimated_cost_usd",
        "recommended_next_action", "follow_up_date", "outcome_notes",
    )
    for col in allowed:
        if col in patch:
            args.append(patch[col])
            sets.append(f"{col} = ${len(args)}")
    if not sets:
        row = await db.fetchrow(
            "SELECT * FROM growth_pipeline_items WHERE tenant_id = $1 AND id = $2", tenant_id, item_id
        )
    else:
        try:
            row = await db.fetchrow(
                f"UPDATE growth_pipeline_items SET {', '.join(sets)} WHERE tenant_id = $1 AND id = $2 RETURNING *",
                *args,
            )
        except CheckViolationError as exc:
            raise BadRequest("Qualified leads and later stages require non-empty evidence_summary.") from exc
    if row is None:
        raise NotFound("Pipeline item not found.")
    total = row["fit_score"] + row["demand_score"] + row["budget_score"] + row["signal_score"]
    await log_activity(
        tenant_id,
        actor_type="user",
        actor_id=user_id,
        action="growth.pipeline.updated",
        entity_type="pipeline_item",
        entity_id=item_id,
        details={"stage": row["stage"], "score": total},
    )
    return {**dict(row), "total_score": total}


async def list_outreach(tenant_id: UUID) -> list[dict[str, Any]]:
    await exec_service._require_company_tenant(tenant_id)
    rows = await db.fetch(
        """
        SELECT o.*, ct.full_name AS contact_name, ct.email AS contact_email, d.status AS decision_status
        FROM growth_outreach_drafts o
        LEFT JOIN growth_contacts ct ON ct.tenant_id = o.tenant_id AND ct.id = o.contact_id
        LEFT JOIN exec_decisions d ON d.tenant_id = o.tenant_id AND d.id = o.decision_id
        WHERE o.tenant_id = $1
        ORDER BY o.created_at DESC
        LIMIT 100
        """,
        tenant_id,
    )
    return [dict(r) for r in rows]


async def create_outreach_draft(tenant_id: UUID, user_id: UUID, data: dict[str, Any]) -> dict[str, Any]:
    await exec_service._require_company_tenant(tenant_id)
    sh = _subject_hash(data["subject"])
    try:
        row = await db.fetchrow(
            """
            INSERT INTO growth_outreach_drafts (
                tenant_id, pipeline_item_id, contact_id, channel, subject, subject_hash,
                body_text, tone, status, created_by, is_simulated
            )
            VALUES ($1, $2, $3, $4, $5, $6, $7, $8, 'draft', $9, $10)
            RETURNING *
            """,
            tenant_id,
            data.get("pipeline_item_id"),
            data.get("contact_id"),
            data["channel"],
            data["subject"].strip(),
            sh,
            data["body_text"],
            data.get("tone", "professional"),
            user_id,
            bool(data.get("is_simulated", False)),
        )
    except UniqueViolationError as exc:
        raise Conflict("Duplicate outreach message to this contact already exists.", code="duplicate_outreach") from exc
    except ForeignKeyViolationError as exc:
        raise BadRequest("Referenced pipeline item or contact not found.") from exc
    return dict(row)


async def submit_outreach_for_approval(tenant_id: UUID, user_id: UUID, draft_id: UUID) -> dict[str, Any]:
    """Create a locked `external_comms` founder decision for an outreach/proposal draft."""
    await exec_service.ensure_executive_office(tenant_id, user_id)
    draft = await db.fetchrow(
        "SELECT * FROM growth_outreach_drafts WHERE tenant_id = $1 AND id = $2",
        tenant_id,
        draft_id,
    )
    if draft is None:
        raise NotFound("Outreach draft not found.")
    if draft["decision_id"] is not None:
        return dict(draft)
    cro_id = await db.fetchval(
        "SELECT id FROM exec_executives WHERE tenant_id = $1 AND role_key = 'cro'",
        tenant_id,
    )
    category = "external_comms"
    prefix = "[SIMULATED] " if draft.get("is_simulated") else ""
    decision = await exec_service.create_decision(
        tenant_id,
        user_id,
        {
            "requesting_executive_id": cro_id,
            "category": category,
            "title": f"{prefix}Approve {draft['channel']}: {draft['subject'][:145]}",
            "summary": draft["body_text"][:1000],
            "justification": "External outreach/proposal requires explicit founder approval.",
            "evidence_refs": [f"outreach:{draft['id']}"],
            "assumptions": [],
            "expected_benefits": "Progress qualified prospect pipeline.",
            "risks": "External communication sent on behalf of Eldrion.",
            "conflicting_positions": [],
            "required_action": "Approve or reject sending.",
            "requires_founder_approval": True,
        },
    )
    updated = await db.fetchrow(
        """
        UPDATE growth_outreach_drafts
        SET status = 'pending_approval', decision_id = $3
        WHERE tenant_id = $1 AND id = $2
        RETURNING *
        """,
        tenant_id,
        draft_id,
        decision["id"],
    )
    return dict(updated)


async def send_outreach(tenant_id: UUID, user_id: UUID, draft_id: UUID) -> dict[str, Any]:
    """Enforce server-side founder approval before marking outreach sent.

    Note: live email dispatch requires connected mailbox credentials (Gmail/Outlook);
    this endpoint enforces approval & idempotency and never claims external delivery succeeded
    without an approved decision.
    """
    await exec_service._require_company_tenant(tenant_id)
    draft = await db.fetchrow(
        "SELECT * FROM growth_outreach_drafts WHERE tenant_id = $1 AND id = $2",
        tenant_id,
        draft_id,
    )
    if draft is None:
        raise NotFound("Outreach draft not found.")
    if draft["status"] == "sent":
        return dict(draft)
    if draft["decision_id"] is None:
        raise Forbidden(
            "Outreach must be submitted to the Founder Decision Center and approved before sending.",
            code="founder_approval_required",
        )
    dec_status = await db.fetchval(
        "SELECT status FROM exec_decisions WHERE tenant_id = $1 AND id = $2",
        tenant_id,
        draft["decision_id"],
    )
    if dec_status != "approved":
        raise Forbidden(
            f"Founder approval not granted (decision status: {dec_status}).",
            code="founder_approval_required",
        )
    updated = await db.fetchrow(
        """
        UPDATE growth_outreach_drafts
        SET status = 'sent', sent_at = now()
        WHERE tenant_id = $1 AND id = $2
        RETURNING *
        """,
        tenant_id,
        draft_id,
    )
    await log_activity(
        tenant_id,
        actor_type="user",
        actor_id=user_id,
        action="growth.outreach.sent",
        entity_type="outreach_draft",
        entity_id=draft_id,
        details={"channel": draft["channel"], "decision_id": str(draft["decision_id"])},
    )
    return dict(updated)


async def list_revenue_entries(tenant_id: UUID) -> list[dict[str, Any]]:
    await exec_service._require_company_tenant(tenant_id)
    return [
        dict(r)
        for r in await db.fetch(
            """
            SELECT r.*, co.name AS company_name
            FROM growth_revenue_ledger r
            LEFT JOIN growth_companies co ON co.tenant_id = r.tenant_id AND co.id = r.company_id
            WHERE r.tenant_id = $1
            ORDER BY r.recorded_at DESC
            LIMIT 200
            """,
            tenant_id,
        )
    ]


async def create_revenue_entry(tenant_id: UUID, user_id: UUID, data: dict[str, Any]) -> dict[str, Any]:
    await exec_service._require_company_tenant(tenant_id)
    try:
        row = await db.fetchrow(
            """
            INSERT INTO growth_revenue_ledger (
                tenant_id, public_id, entry_kind, pipeline_item_id, company_id,
                description, amount_usd, cost_usd, status, due_date, renewal_date,
                evidence_ref, recorded_by, is_simulated
            )
            VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10, $11, $12, $13, $14)
            RETURNING *
            """,
            tenant_id,
            new_public_id("rev"),
            data["entry_kind"],
            data.get("pipeline_item_id"),
            data.get("company_id"),
            data["description"].strip(),
            data["amount_usd"],
            data["cost_usd"],
            data["status"],
            data.get("due_date"),
            data.get("renewal_date"),
            data.get("evidence_ref", ""),
            user_id,
            bool(data.get("is_simulated", False)),
        )
    except CheckViolationError as exc:
        raise BadRequest("Collected revenue entries require verifiable payment evidence_ref.") from exc
    except ForeignKeyViolationError as exc:
        raise BadRequest("Referenced pipeline item or company not found.") from exc
    await log_activity(
        tenant_id,
        actor_type="user",
        actor_id=user_id,
        action="growth.revenue.recorded",
        entity_type="revenue_entry",
        entity_id=row["id"],
        details={"kind": row["entry_kind"], "amount_usd": float(row["amount_usd"])},
    )
    return dict(row)


async def revenue_summary(tenant_id: UUID, *, include_simulated: bool = False) -> dict[str, Any]:
    """Strictly separate actual vs simulated AND booked, invoiced, collected, receivables & renewals."""
    await exec_service._require_company_tenant(tenant_id)
    today = date.today()
    rows = await db.fetch(
        """
        SELECT entry_kind, amount_usd, cost_usd, status, due_date, renewal_date, is_simulated
        FROM growth_revenue_ledger
        WHERE tenant_id = $1
        """,
        tenant_id,
    )
    booked = invoiced = collected = total_cost = receivables = renewals_due = simulated_total = 0.0
    overdue_invoices = 0
    for r in rows:
        amt = float(r["amount_usd"])
        cost = float(r["cost_usd"])
        if r["is_simulated"]:
            simulated_total += amt
            if not include_simulated:
                continue
        if r["entry_kind"] == "booked":
            booked += amt
            total_cost += cost
        elif r["entry_kind"] == "invoiced":
            invoiced += amt
            if r["status"] in ("open", "partial", "overdue"):
                receivables += amt
                if r["due_date"] and r["due_date"] < today:
                    overdue_invoices += 1
        elif r["entry_kind"] == "collected":
            collected += amt
        elif r["entry_kind"] == "renewal" and r["status"] in ("open", "overdue"):
            renewals_due += amt

    gross_margin_usd = booked - total_cost
    gross_margin_pct = round((gross_margin_usd / booked) * 100.0, 1) if booked > 0 else 0.0
    return {
        "scope": "all_including_simulated" if include_simulated else "actual_only",
        "booked_usd": round(booked, 2),
        "invoiced_usd": round(invoiced, 2),
        "collected_usd": round(collected, 2),
        "receivables_usd": round(receivables, 2),
        "overdue_invoices": overdue_invoices,
        "renewals_open_usd": round(renewals_due, 2),
        "estimated_cost_usd": round(total_cost, 2),
        "gross_margin_usd": round(gross_margin_usd, 2),
        "gross_margin_pct": gross_margin_pct,
        "simulated_excluded_usd": round(simulated_total, 2) if not include_simulated else 0.0,
    }


async def profitability_report(tenant_id: UUID) -> dict[str, Any]:
    """Unit economics & margin audit across offers and ACTUAL deals (excludes simulated)."""
    offers = await list_offers(tenant_id)
    deals = await db.fetch(
        """
        SELECT id, title, stage, estimated_value_usd, estimated_cost_usd, is_simulated
        FROM growth_pipeline_items
        WHERE tenant_id = $1 AND is_simulated = false AND stage NOT IN ('lost')
        """,
        tenant_id,
    )
    deal_rows = []
    for d in deals:
        val = float(d["estimated_value_usd"] or 0)
        cost = float(d["estimated_cost_usd"] or 0)
        margin = val - cost
        pct = round((margin / val) * 100.0, 1) if val > 0 else 0.0
        deal_rows.append(
            {
                "id": str(d["id"]),
                "title": d["title"],
                "stage": d["stage"],
                "estimated_value_usd": val,
                "estimated_cost_usd": cost,
                "estimated_margin_usd": round(margin, 2),
                "estimated_margin_pct": pct,
            }
        )
    return {
        "offers": offers,
        "below_target_offers": [o for o in offers if o["below_target_margin"]],
        "actual_pipeline_deals": deal_rows,
        "total_actual_pipeline_margin_usd": round(sum(d["estimated_margin_usd"] for d in deal_rows), 2),
    }


async def list_retention(tenant_id: UUID, *, include_simulated: bool = False) -> list[dict[str, Any]]:
    await exec_service._require_company_tenant(tenant_id)
    today = date.today()
    rows = await db.fetch(
        """
        SELECT r.*, co.name AS company_name, o.name AS offer_name,
               (r.renewal_date IS NOT NULL AND r.renewal_date < $3 AND r.health_status <> 'churned') AS is_overdue
        FROM growth_retention_accounts r
        JOIN growth_companies co ON co.tenant_id = r.tenant_id AND co.id = r.company_id
        LEFT JOIN growth_offers o ON o.tenant_id = r.tenant_id AND o.id = r.offer_id
        WHERE r.tenant_id = $1 AND ($2::boolean OR r.is_simulated = false)
        ORDER BY r.renewal_date NULLS LAST, r.created_at DESC
        """,
        tenant_id,
        include_simulated,
        today,
    )
    return [dict(r) for r in rows]


async def create_retention(tenant_id: UUID, data: dict[str, Any]) -> dict[str, Any]:
    await exec_service._require_company_tenant(tenant_id)
    is_sim = bool(data.get("is_simulated", False))
    evidence = (data.get("evidence_ref") or "").strip()
    if not is_sim and not evidence:
        raise BadRequest(
            "Non-simulated customer retention records require verifiable contract/payment evidence_ref."
        )
    try:
        row = await db.fetchrow(
            """
            INSERT INTO growth_retention_accounts (
                tenant_id, company_id, offer_id, contract_value_usd, billing_cycle,
                renewal_date, health_status, risk_reason, expansion_note, evidence_ref, is_simulated
            )
            VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10, $11)
            RETURNING *
            """,
            tenant_id,
            data["company_id"],
            data.get("offer_id"),
            data["contract_value_usd"],
            data["billing_cycle"],
            data.get("renewal_date"),
            data["health_status"],
            data.get("risk_reason", ""),
            data.get("expansion_note", ""),
            evidence,
            is_sim,
        )
    except UniqueViolationError as exc:
        raise Conflict("Retention record already exists for this company.") from exc
    except ForeignKeyViolationError as exc:
        raise BadRequest("Company or offer not found in this workspace.") from exc
    await log_activity(
        tenant_id,
        actor_type="user",
        actor_id=None,
        action="growth.retention.created",
        entity_type="retention_account",
        entity_id=row["id"],
        details={"is_simulated": is_sim, "health_status": row["health_status"]},
    )
    return dict(row)


async def update_retention(tenant_id: UUID, retention_id: UUID, patch: dict[str, Any]) -> dict[str, Any]:
    await exec_service._require_company_tenant(tenant_id)
    sets, args = [], [tenant_id, retention_id]
    for col in ("health_status", "renewal_date", "risk_reason", "expansion_note", "contract_value_usd", "evidence_ref"):
        if col in patch:
            args.append(patch[col])
            sets.append(f"{col} = ${len(args)}")
    if not sets:
        row = await db.fetchrow(
            "SELECT * FROM growth_retention_accounts WHERE tenant_id = $1 AND id = $2", tenant_id, retention_id
        )
    else:
        row = await db.fetchrow(
            f"UPDATE growth_retention_accounts SET {', '.join(sets)} WHERE tenant_id = $1 AND id = $2 RETURNING *",
            *args,
        )
    if row is None:
        raise NotFound("Retention account not found.")
    await log_activity(
        tenant_id,
        actor_type="user",
        actor_id=None,
        action="growth.retention.updated",
        entity_type="retention_account",
        entity_id=retention_id,
        details={"health_status": row["health_status"]},
    )
    return dict(row)


async def founder_revenue_brief(tenant_id: UUID) -> dict[str, Any]:
    """Ranked highest-value actions for the founder to close REAL revenue (excludes simulated)."""
    await exec_service._require_company_tenant(tenant_id)
    today = date.today()
    soon = today + timedelta(days=30)

    rev = await revenue_summary(tenant_id, include_simulated=False)
    prof = await profitability_report(tenant_id)
    retention = await list_retention(tenant_id, include_simulated=False)

    pending_outreach = await db.fetch(
        """
        SELECT o.id, o.subject, o.channel, ct.full_name AS contact_name
        FROM growth_outreach_drafts o
        LEFT JOIN growth_contacts ct ON ct.tenant_id = o.tenant_id AND ct.id = o.contact_id
        WHERE o.tenant_id = $1 AND o.is_simulated = false AND o.status = 'pending_approval'
        ORDER BY o.created_at ASC LIMIT 10
        """,
        tenant_id,
    )
    high_value_deals = await db.fetch(
        """
        SELECT id, title, stage, estimated_value_usd, recommended_next_action,
               (fit_score + demand_score + budget_score + signal_score)::int AS score
        FROM growth_pipeline_items
        WHERE tenant_id = $1 AND is_simulated = false
          AND stage IN ('qualified_lead', 'opportunity', 'proposal', 'negotiation')
        ORDER BY estimated_value_usd DESC NULLS LAST, score DESC
        LIMIT 10
        """,
        tenant_id,
    )
    renewals_due = [
        r for r in retention if r["renewal_date"] and r["renewal_date"] <= soon and r["health_status"] != "churned"
    ]
    actions: list[dict[str, Any]] = []
    if rev["overdue_invoices"] > 0:
        actions.append(
            {
                "priority": 1,
                "kind": "collect_receivables",
                "title": f"Follow up on {rev['overdue_invoices']} overdue invoice(s) (${rev['receivables_usd']:.2f})",
                "impact_usd": rev["receivables_usd"],
            }
        )
    for o in pending_outreach:
        actions.append(
            {
                "priority": 2,
                "kind": "approve_outreach",
                "title": f"Review & approve {o['channel']}: {o['subject']}",
                "entity_id": str(o["id"]),
            }
        )
    for d in high_value_deals:
        actions.append(
            {
                "priority": 3,
                "kind": "advance_deal",
                "title": f"[{d['stage']}] {d['title']} — {d['recommended_next_action'] or 'Advance next step'}",
                "impact_usd": float(d["estimated_value_usd"]) if d["estimated_value_usd"] is not None else None,
                "entity_id": str(d["id"]),
            }
        )
    for r in renewals_due:
        actions.append(
            {
                "priority": 4,
                "kind": "retention_renewal",
                "title": f"Renewal due {r['renewal_date']}: {r['company_name']} ({r['health_status']})",
                "impact_usd": float(r["contract_value_usd"]),
            }
        )
    for o in prof["below_target_offers"]:
        actions.append(
            {
                "priority": 5,
                "kind": "margin_warning",
                "title": f"Below-target margin on {o['name']}: {o['gross_margin_pct']}% < {o['target_margin_pct']}%",
            }
        )
    return {
        "actual_revenue": rev,
        "below_target_offers_count": len(prof["below_target_offers"]),
        "renewals_due_30d": len(renewals_due),
        "ranked_actions": actions[:15],
    }


async def cmo_dashboard(tenant_id: UUID) -> dict[str, Any]:
    """CMO view: markets, demand provenance, competitors, positioning & differentiation."""
    await exec_service._require_company_tenant(tenant_id)
    markets = await list_markets(tenant_id)
    competitors = await list_competitors(tenant_id)
    return {
        "role": "cmo",
        "markets_total": len(markets),
        "verified_markets": sum(1 for m in markets if m["data_provenance"] == "verified"),
        "estimated_markets": sum(1 for m in markets if m["data_provenance"] == "ai_estimate"),
        "competitors_total": len(competitors),
        "markets": markets[:20],
        "competitors": competitors[:20],
    }


async def cro_dashboard(tenant_id: UUID, *, include_simulated: bool = False) -> dict[str, Any]:
    """CRO view: qualified prospects, pipeline funnel, revenue separation & top founder actions."""
    await exec_service._require_company_tenant(tenant_id)
    pipeline = await list_pipeline(tenant_id, include_simulated=include_simulated)
    contacts = await list_contacts(tenant_id)
    rev = await revenue_summary(tenant_id, include_simulated=include_simulated)
    stage_counts: dict[str, int] = {}
    pipeline_value = 0.0
    for p in pipeline:
        stage_counts[p["stage"]] = stage_counts.get(p["stage"], 0) + 1
        if p["stage"] not in ("lost",) and p["estimated_value_usd"] is not None:
            pipeline_value += float(p["estimated_value_usd"])
    won = stage_counts.get("won", 0)
    lost = stage_counts.get("lost", 0)
    conversion_rate = round((won / (won + lost)) * 100.0, 1) if (won + lost) > 0 else 0.0
    top_actions = [
        {
            "pipeline_id": str(p["id"]),
            "title": p["title"],
            "stage": p["stage"],
            "score": p["total_score"],
            "estimated_value_usd": float(p["estimated_value_usd"]) if p["estimated_value_usd"] is not None else None,
            "recommended_next_action": p["recommended_next_action"],
            "follow_up_date": str(p["follow_up_date"]) if p["follow_up_date"] else None,
        }
        for p in pipeline
        if p["stage"] in ("qualified_lead", "opportunity", "proposal", "negotiation")
    ][:10]
    return {
        "role": "cro",
        "pipeline_total": len(pipeline),
        "pipeline_value_usd": round(pipeline_value, 2),
        "stage_counts": stage_counts,
        "conversion_rate_pct": conversion_rate,
        "contacts_total": len(contacts),
        "stale_contacts": sum(1 for c in contacts if c["is_stale"]),
        "revenue": rev,
        "top_revenue_actions": top_actions,
    }
