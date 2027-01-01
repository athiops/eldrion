"""Phase 7 Checkpoint 3: Sales Execution & Customer Conversion.

Implements:
- Versioned proposals & scope history (with founder approval gate before external delivery).
- Versioned INR/USD quotations with discount/margin recalculation & approval invalidation on edits.
- Email-account-attributed outreach send gate (reuses `email_intel` & enforces honest OAuth blocks).
- Append-only `growth_approval_history` & `growth_sales_events` conversion funnel tracking.
- Extended 10-question CEO/CRO Founder Daily Revenue Briefing (grounded strictly in actual records).
- Strict actual-vs-simulated separation and company-workspace isolation.
"""

from __future__ import annotations

import json
from datetime import UTC, date, datetime, timedelta
from typing import Any
from uuid import UUID, uuid4

from asyncpg import CheckViolationError, ForeignKeyViolationError

from demarly import db
from demarly.activity import log_activity
from demarly.errors import BadRequest, Forbidden, NotFound
from demarly.features.email_intel import service as email_service
from demarly.features.executives import service as exec_service
from demarly.ids import new_public_id

from .offers_catalog import PLANNING_INR_PER_USD

_FX = float(PLANNING_INR_PER_USD)
_TARGET_MARGIN_FLOOR = 60.0


def _calc_margin_pct(
    currency: str,
    net_amount: float,
    labor_usd: float,
    infra_usd: float,
    third_party_usd: float,
) -> float:
    total_cost_usd = labor_usd + infra_usd + third_party_usd
    cost_in_curr = total_cost_usd * _FX if currency == "INR" else total_cost_usd
    if net_amount <= 0:
        return 0.0
    return round(((net_amount - cost_in_curr) / net_amount) * 100.0, 1)


async def _append_approval_history(
    tenant_id: UUID,
    *,
    entity_type: str,
    entity_id: UUID,
    action: str,
    actor_id: UUID | None,
    decision_id: UUID | None = None,
    note: str = "",
    snapshot: dict[str, Any] | None = None,
) -> None:
    await db.execute(
        """
        INSERT INTO growth_approval_history (
            tenant_id, entity_type, entity_id, action, decision_id, actor_id, note, snapshot
        )
        VALUES ($1, $2, $3, $4, $5, $6, $7, $8::jsonb)
        """,
        tenant_id,
        entity_type,
        entity_id,
        action,
        decision_id,
        actor_id,
        note[:500],
        json.dumps(snapshot or {}, default=str),
    )


# --- Proposals (versioned + founder approval before delivery) ---


async def list_proposals(tenant_id: UUID, *, include_simulated: bool = False) -> list[dict[str, Any]]:
    await exec_service._require_company_tenant(tenant_id)
    rows = await db.fetch(
        """
        SELECT p.*, co.name AS company_name, o.name AS offer_name, d.status AS decision_status
        FROM growth_proposals p
        JOIN growth_companies co ON co.tenant_id = p.tenant_id AND co.id = p.company_id
        LEFT JOIN growth_offers o ON o.tenant_id = p.tenant_id AND o.id = p.offer_id
        LEFT JOIN exec_decisions d ON d.tenant_id = p.tenant_id AND d.id = p.decision_id
        WHERE p.tenant_id = $1 AND ($2::boolean OR p.is_simulated = false)
        ORDER BY p.created_at DESC
        LIMIT 200
        """,
        tenant_id,
        include_simulated,
    )
    out = []
    for r in rows:
        item = dict(r)
        for col in ("milestones", "payment_schedule"):
            if isinstance(item.get(col), str):
                item[col] = json.loads(item[col])
        out.append(item)
    return out


async def create_proposal(tenant_id: UUID, user_id: UUID, data: dict[str, Any]) -> dict[str, Any]:
    await exec_service.ensure_executive_office(tenant_id, user_id)
    offer = None
    if data.get("offer_id"):
        offer = await db.fetchrow(
            "SELECT * FROM growth_offers WHERE tenant_id = $1 AND id = $2", tenant_id, data["offer_id"]
        )
        if offer is None:
            raise BadRequest("Offer not found in this workspace.")

    company = await db.fetchrow(
        "SELECT * FROM growth_companies WHERE tenant_id = $1 AND id = $2", tenant_id, data["company_id"]
    )
    if company is None:
        raise BadRequest("Company not found in this workspace.")

    currency = data.get("currency") or (offer["currency"] if offer else "INR")
    if data.get("price_amount") is not None:
        price_amt = float(data["price_amount"])
    elif offer is not None:
        price_amt = float(offer["price_inr"] if (currency == "INR" and offer["price_inr"]) else offer["price_usd"])
    else:
        raise BadRequest("price_amount is required when no offer_id is supplied.")

    discount_pct = float(data.get("discount_pct") or 0)
    net_amt = round(price_amt * (1.0 - discount_pct / 100.0), 2)
    labor = float(data["labor_cost_usd"]) if data.get("labor_cost_usd") is not None else (
        float(offer["estimated_cost_usd"]) if offer else 0.0
    )
    infra = float(data["infra_cost_usd"]) if data.get("infra_cost_usd") is not None else (
        float(offer["infra_cost_usd"]) if offer else 0.0
    )
    third_p = float(data["third_party_cost_usd"]) if data.get("third_party_cost_usd") is not None else (
        float(offer["third_party_cost_usd"]) if offer else 0.0
    )
    margin_pct = _calc_margin_pct(currency, net_amt, labor, infra, third_p)

    deliverables = list(data.get("deliverables") or (offer["deliverables"] if offer else []))
    exclusions = list(data.get("exclusions") or (offer["exclusions"] if offer else []))
    pay_sched = data.get("payment_schedule")
    if pay_sched is None and offer and offer["payment_milestones"]:
        raw_pm = offer["payment_milestones"]
        pay_sched = json.loads(raw_pm) if isinstance(raw_pm, str) else raw_pm
    pay_sched = pay_sched or []

    group_id = data.get("proposal_group_id") or uuid4()
    version = 1
    if data.get("proposal_group_id"):
        max_v = await db.fetchval(
            """
            SELECT COALESCE(MAX(version_number), 0)
            FROM growth_proposals
            WHERE tenant_id = $1 AND proposal_group_id = $2
            """,
            tenant_id,
            group_id,
        )
        version = int(max_v) + 1
        await db.execute(
            """
            UPDATE growth_proposals
            SET status = 'superseded'
            WHERE tenant_id = $1 AND proposal_group_id = $2 AND status IN ('draft', 'pending_approval', 'approved')
            """,
            tenant_id,
            group_id,
        )

    is_sim = bool(data.get("is_simulated", False))
    try:
        row = await db.fetchrow(
            """
            INSERT INTO growth_proposals (
                tenant_id, public_id, proposal_group_id, version_number, company_id,
                pipeline_item_id, offer_id, title, problem_evidence, opportunity_summary,
                solution_scope, deliverables, exclusions, timeline_weeks, milestones,
                payment_schedule, currency, price_amount, discount_pct, net_amount,
                labor_cost_usd, infra_cost_usd, third_party_cost_usd, gross_margin_pct,
                commercial_risks, valid_until, change_summary, is_simulated, created_by
            )
            VALUES (
                $1, $2, $3, $4, $5, $6, $7, $8, $9, $10,
                $11, $12, $13, $14, $15::jsonb, $16::jsonb, $17, $18, $19, $20,
                $21, $22, $23, $24, $25, $26, $27, $28, $29
            )
            RETURNING *
            """,
            tenant_id,
            new_public_id("prp"),
            group_id,
            version,
            data["company_id"],
            data.get("pipeline_item_id"),
            data.get("offer_id"),
            data["title"].strip(),
            data.get("problem_evidence") or company["evidence_summary"] or "",
            data.get("opportunity_summary") or "",
            data.get("solution_scope") or (offer["description"] if offer else ""),
            deliverables,
            exclusions,
            int(data.get("timeline_weeks") or (offer["timeline_weeks"] if offer else 0)),
            json.dumps(data.get("milestones") or [], default=str),
            json.dumps(pay_sched, default=str),
            currency,
            price_amt,
            discount_pct,
            net_amt,
            labor,
            infra,
            third_p,
            margin_pct,
            data.get("commercial_risks") or (offer["delivery_risks"] if offer else ""),
            data.get("valid_until") or (date.today() + timedelta(days=30)),
            data.get("change_summary") or ("Initial draft" if version == 1 else f"Revision v{version}"),
            is_sim,
            user_id,
        )
    except ForeignKeyViolationError as exc:
        raise BadRequest("Referenced company, pipeline item, or offer not found.") from exc

    await _append_approval_history(
        tenant_id,
        entity_type="proposal",
        entity_id=row["id"],
        action="created",
        actor_id=user_id,
        note=f"v{version} {currency} {net_amt:,.2f} (margin {margin_pct}%)",
        snapshot={"version": version, "currency": currency, "net_amount": net_amt, "margin_pct": margin_pct},
    )
    await log_activity(
        tenant_id,
        actor_type="user",
        actor_id=user_id,
        action="growth.proposal.created",
        entity_type="growth_proposal",
        entity_id=row["id"],
        details={"version": version, "is_simulated": is_sim, "gross_margin_pct": margin_pct},
    )
    return dict(row)


async def submit_proposal_for_approval(tenant_id: UUID, user_id: UUID, proposal_id: UUID) -> dict[str, Any]:
    await exec_service.ensure_executive_office(tenant_id, user_id)
    prop = await db.fetchrow(
        "SELECT * FROM growth_proposals WHERE tenant_id = $1 AND id = $2", tenant_id, proposal_id
    )
    if prop is None:
        raise NotFound("Proposal not found.")
    if prop["status"] in ("delivered", "accepted", "superseded"):
        raise BadRequest(f"Proposal in status '{prop['status']}' cannot be resubmitted.")
    cro_id = await db.fetchval("SELECT id FROM exec_executives WHERE tenant_id = $1 AND role_key = 'cro'", tenant_id)
    prefix = "[SIMULATED] " if prop["is_simulated"] else ""
    decision = await exec_service.create_decision(
        tenant_id,
        user_id,
        {
            "requesting_executive_id": cro_id,
            "category": "finance",
            "title": f"{prefix}Approve proposal v{prop['version_number']}: {prop['title'][:130]}",
            "summary": (
                f"{prop['currency']} {float(prop['net_amount']):,.2f} "
                f"(discount {prop['discount_pct']}%, margin {prop['gross_margin_pct']}%)."
            ),
            "justification": "Proposals, scope, and commercial terms require explicit founder approval.",
            "evidence_refs": [f"proposal:{prop['id']}"],
            "assumptions": [],
            "expected_benefits": "Advance opportunity toward signed contract.",
            "risks": prop["commercial_risks"][:400] or "Scope creep or unvalidated budget.",
            "conflicting_positions": [],
            "required_action": "Approve or reject this proposal version before external delivery.",
            "requires_founder_approval": True,
        },
    )
    updated = await db.fetchrow(
        """
        UPDATE growth_proposals
        SET status = 'pending_approval', decision_id = $3
        WHERE tenant_id = $1 AND id = $2
        RETURNING *
        """,
        tenant_id,
        proposal_id,
        decision["id"],
    )
    await _append_approval_history(
        tenant_id,
        entity_type="proposal",
        entity_id=proposal_id,
        action="submitted",
        decision_id=decision["id"],
        actor_id=user_id,
    )
    return dict(updated)


async def deliver_proposal(tenant_id: UUID, user_id: UUID, proposal_id: UUID) -> dict[str, Any]:
    await exec_service._require_company_tenant(tenant_id)
    prop = await db.fetchrow(
        "SELECT * FROM growth_proposals WHERE tenant_id = $1 AND id = $2", tenant_id, proposal_id
    )
    if prop is None:
        raise NotFound("Proposal not found.")
    if prop["decision_id"] is None:
        raise Forbidden("Founder approval required before delivering proposal.", code="founder_approval_required")
    dec_status = await db.fetchval(
        "SELECT status FROM exec_decisions WHERE tenant_id = $1 AND id = $2", tenant_id, prop["decision_id"]
    )
    if dec_status != "approved":
        raise Forbidden(
            f"Proposal cannot be delivered (decision status: {dec_status}).", code="founder_approval_required"
        )
    updated = await db.fetchrow(
        """
        UPDATE growth_proposals
        SET status = 'delivered', approved_at = COALESCE(approved_at, now()), delivered_at = now()
        WHERE tenant_id = $1 AND id = $2
        RETURNING *
        """,
        tenant_id,
        proposal_id,
    )
    await _append_approval_history(
        tenant_id,
        entity_type="proposal",
        entity_id=proposal_id,
        action="delivered",
        decision_id=prop["decision_id"],
        actor_id=user_id,
    )
    await record_sales_event(
        tenant_id,
        user_id,
        {
            "company_id": prop["company_id"],
            "pipeline_item_id": prop["pipeline_item_id"],
            "proposal_id": proposal_id,
            "event_kind": "proposal_delivered",
            "summary": f"Delivered approved proposal v{prop['version_number']}: {prop['title']}",
            "is_simulated": prop["is_simulated"],
        },
    )
    return dict(updated)


# --- Quotations (versioned + discount/margin recalculation + approval invalidation) ---


async def list_quotations(tenant_id: UUID, *, include_simulated: bool = False) -> list[dict[str, Any]]:
    await exec_service._require_company_tenant(tenant_id)
    rows = await db.fetch(
        """
        SELECT q.*, co.name AS company_name, d.status AS decision_status
        FROM growth_quotations q
        JOIN growth_companies co ON co.tenant_id = q.tenant_id AND co.id = q.company_id
        LEFT JOIN exec_decisions d ON d.tenant_id = q.tenant_id AND d.id = q.decision_id
        WHERE q.tenant_id = $1 AND ($2::boolean OR q.is_simulated = false)
        ORDER BY q.created_at DESC
        LIMIT 200
        """,
        tenant_id,
        include_simulated,
    )
    return [dict(r) for r in rows]


async def create_quotation(tenant_id: UUID, user_id: UUID, data: dict[str, Any]) -> dict[str, Any]:
    await exec_service.ensure_executive_office(tenant_id, user_id)
    currency = data.get("currency", "INR")
    subtotal = float(data["subtotal_amount"])
    disc_pct = float(data.get("discount_pct") or 0)
    disc_amt = round(subtotal * (disc_pct / 100.0), 2)
    net_amt = round(subtotal - disc_amt, 2)
    labor = float(data.get("labor_cost_usd") or 0)
    infra = float(data.get("infra_cost_usd") or 0)
    third_p = float(data.get("third_party_cost_usd") or 0)
    margin_pct = _calc_margin_pct(currency, net_amt, labor, infra, third_p)
    below_floor = margin_pct < _TARGET_MARGIN_FLOOR
    group_id = data.get("quote_group_id") or uuid4()
    version = 1
    if data.get("quote_group_id"):
        max_v = await db.fetchval(
            """
            SELECT COALESCE(MAX(version_number), 0)
            FROM growth_quotations
            WHERE tenant_id = $1 AND quote_group_id = $2
            """,
            tenant_id,
            group_id,
        )
        version = int(max_v) + 1
    row = await db.fetchrow(
        """
        INSERT INTO growth_quotations (
            tenant_id, public_id, quote_group_id, version_number, company_id,
            proposal_id, offer_id, currency, subtotal_amount, discount_pct,
            discount_amount, net_amount, labor_cost_usd, infra_cost_usd, third_party_cost_usd,
            gross_margin_pct, below_target_margin, payment_milestones, valid_until,
            is_simulated, created_by
        )
        VALUES (
            $1, $2, $3, $4, $5, $6, $7, $8, $9, $10,
            $11, $12, $13, $14, $15, $16, $17, $18::jsonb, $19, $20, $21
        )
        RETURNING *
        """,
        tenant_id,
        new_public_id("qte"),
        group_id,
        version,
        data["company_id"],
        data.get("proposal_id"),
        data.get("offer_id"),
        currency,
        subtotal,
        disc_pct,
        disc_amt,
        net_amt,
        labor,
        infra,
        third_p,
        margin_pct,
        below_floor,
        json.dumps(data.get("payment_milestones") or [], default=str),
        data.get("valid_until") or (date.today() + timedelta(days=15)),
        bool(data.get("is_simulated", False)),
        user_id,
    )
    await _append_approval_history(
        tenant_id,
        entity_type="quotation",
        entity_id=row["id"],
        action="created",
        actor_id=user_id,
        note=f"{currency} {net_amt:,.2f} (disc {disc_pct}%, margin {margin_pct}%)",
    )
    return dict(row)


async def submit_quotation_for_approval(tenant_id: UUID, user_id: UUID, quote_id: UUID) -> dict[str, Any]:
    await exec_service.ensure_executive_office(tenant_id, user_id)
    q = await db.fetchrow("SELECT * FROM growth_quotations WHERE tenant_id = $1 AND id = $2", tenant_id, quote_id)
    if q is None:
        raise NotFound("Quotation not found.")
    cfo_id = await db.fetchval("SELECT id FROM exec_executives WHERE tenant_id = $1 AND role_key = 'cfo'", tenant_id)
    prefix = "[SIMULATED] " if q["is_simulated"] else ""
    decision = await exec_service.create_decision(
        tenant_id,
        user_id,
        {
            "requesting_executive_id": cfo_id,
            "category": "finance",
            "title": f"{prefix}Approve quotation {q['public_id']} ({q['currency']} {float(q['net_amount']):,.2f})",
            "summary": (
                f"Discount {q['discount_pct']}%, margin {q['gross_margin_pct']}% "
                f"({'BELOW FLOOR' if q['below_target_margin'] else 'OK'})."
            ),
            "justification": "Final prices and discounts require explicit founder approval.",
            "evidence_refs": [f"quotation:{q['id']}"],
            "assumptions": [],
            "expected_benefits": "Enable compliant quotation delivery.",
            "risks": "Discount or cost change invalidates approval.",
            "conflicting_positions": [],
            "required_action": "Approve or reject this quotation.",
            "requires_founder_approval": True,
        },
    )
    updated = await db.fetchrow(
        """
        UPDATE growth_quotations
        SET status = 'pending_approval', decision_id = $3
        WHERE tenant_id = $1 AND id = $2
        RETURNING *
        """,
        tenant_id,
        quote_id,
        decision["id"],
    )
    await _append_approval_history(
        tenant_id,
        entity_type="quotation",
        entity_id=quote_id,
        action="submitted",
        decision_id=decision["id"],
        actor_id=user_id,
    )
    return dict(updated)


async def update_quotation_pricing(
    tenant_id: UUID, user_id: UUID, quote_id: UUID, patch: dict[str, Any]
) -> dict[str, Any]:
    """Recalculate discount/margin AND invalidate any existing approval on pricing/cost change."""
    await exec_service._require_company_tenant(tenant_id)
    q = await db.fetchrow("SELECT * FROM growth_quotations WHERE tenant_id = $1 AND id = $2", tenant_id, quote_id)
    if q is None:
        raise NotFound("Quotation not found.")
    currency = patch.get("currency", q["currency"])
    subtotal = float(patch.get("subtotal_amount", q["subtotal_amount"]))
    disc_pct = float(patch.get("discount_pct", q["discount_pct"]))
    disc_amt = round(subtotal * (disc_pct / 100.0), 2)
    net_amt = round(subtotal - disc_amt, 2)
    labor = float(patch.get("labor_cost_usd", q["labor_cost_usd"]))
    infra = float(patch.get("infra_cost_usd", q["infra_cost_usd"]))
    third_p = float(patch.get("third_party_cost_usd", q["third_party_cost_usd"]))
    margin_pct = _calc_margin_pct(currency, net_amt, labor, infra, third_p)
    below_floor = margin_pct < _TARGET_MARGIN_FLOOR
    was_approved_or_pending = q["status"] in ("pending_approval", "approved", "sent") or q["decision_id"] is not None
    new_status = "invalidated" if was_approved_or_pending else "draft"
    reason = str(patch.get("reason") or "Pricing, discount, or cost changed after submission/approval.")
    updated = await db.fetchrow(
        """
        UPDATE growth_quotations
        SET currency = $3, subtotal_amount = $4, discount_pct = $5, discount_amount = $6,
            net_amount = $7, labor_cost_usd = $8, infra_cost_usd = $9, third_party_cost_usd = $10,
            gross_margin_pct = $11, below_target_margin = $12, status = $13,
            decision_id = NULL, approved_at = NULL,
            invalidation_reason = CASE WHEN $14::boolean THEN $15 ELSE invalidation_reason END
        WHERE tenant_id = $1 AND id = $2
        RETURNING *
        """,
        tenant_id,
        quote_id,
        currency,
        subtotal,
        disc_pct,
        disc_amt,
        net_amt,
        labor,
        infra,
        third_p,
        margin_pct,
        below_floor,
        new_status,
        was_approved_or_pending,
        reason,
    )
    if was_approved_or_pending:
        await _append_approval_history(
            tenant_id,
            entity_type="quotation",
            entity_id=quote_id,
            action="invalidated",
            decision_id=q["decision_id"],
            actor_id=user_id,
            note=reason,
            snapshot={"new_net_amount": net_amt, "new_margin_pct": margin_pct},
        )
    return dict(updated)


# --- Sales Events, Replies, Meetings & Lost Reasons ---


async def record_sales_event(tenant_id: UUID, user_id: UUID, data: dict[str, Any]) -> dict[str, Any]:
    await exec_service._require_company_tenant(tenant_id)
    kind = data["event_kind"]
    lost_reason = (data.get("lost_reason") or "").strip()
    if kind == "lost" and not lost_reason:
        raise BadRequest("lost_reason is required when recording a lost event.")
    try:
        row = await db.fetchrow(
            """
            INSERT INTO growth_sales_events (
                tenant_id, company_id, pipeline_item_id, outreach_id, proposal_id,
                email_thread_id, event_kind, lost_reason, summary, customer_response,
                objection_note, evidence_ref, is_simulated, actor_id
            )
            VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10, $11, $12, $13, $14)
            RETURNING *
            """,
            tenant_id,
            data["company_id"],
            data.get("pipeline_item_id"),
            data.get("outreach_id"),
            data.get("proposal_id"),
            data.get("email_thread_id"),
            kind,
            lost_reason,
            data["summary"].strip(),
            data.get("customer_response", ""),
            data.get("objection_note", ""),
            data.get("evidence_ref", ""),
            bool(data.get("is_simulated", False)),
            user_id,
        )
    except CheckViolationError as exc:
        raise BadRequest("Invalid event_kind or missing lost_reason.") from exc
    except ForeignKeyViolationError as exc:
        raise BadRequest("Referenced company/pipeline/outreach/proposal/thread not found in this workspace.") from exc

    if data.get("pipeline_item_id"):
        stage_map = {
            "proposal_delivered": "proposal",
            "negotiation": "negotiation",
            "won": "won",
            "lost": "lost",
        }
        if kind in stage_map:
            await db.execute(
                """
                UPDATE growth_pipeline_items
                SET stage = $3,
                    lost_reason = CASE WHEN $3 = 'lost' THEN $4 ELSE lost_reason END
                WHERE tenant_id = $1 AND id = $2 AND (
                    $3 <> 'won' AND $3 <> 'proposal' OR length(btrim(evidence_summary)) > 0
                )
                """,
                tenant_id,
                data["pipeline_item_id"],
                stage_map[kind],
                lost_reason,
            )
    await log_activity(
        tenant_id,
        actor_type="user",
        actor_id=user_id,
        action=f"growth.sales_event.{kind}",
        entity_type="growth_company",
        entity_id=data["company_id"],
        details={"event_kind": kind, "lost_reason": lost_reason, "is_simulated": bool(data.get("is_simulated", False))},
    )
    return dict(row)


async def list_sales_events(tenant_id: UUID, *, include_simulated: bool = False) -> list[dict[str, Any]]:
    await exec_service._require_company_tenant(tenant_id)
    rows = await db.fetch(
        """
        SELECT e.*, co.name AS company_name
        FROM growth_sales_events e
        JOIN growth_companies co ON co.tenant_id = e.tenant_id AND co.id = e.company_id
        WHERE e.tenant_id = $1 AND ($2::boolean OR e.is_simulated = false)
        ORDER BY e.created_at DESC
        LIMIT 200
        """,
        tenant_id,
        include_simulated,
    )
    return [dict(r) for r in rows]


async def get_approval_history(
    tenant_id: UUID, *, entity_type: str | None = None, entity_id: UUID | None = None
) -> list[dict[str, Any]]:
    await exec_service._require_company_tenant(tenant_id)
    rows = await db.fetch(
        """
        SELECT * FROM growth_approval_history
        WHERE tenant_id = $1
          AND ($2::text IS NULL OR entity_type = $2)
          AND ($3::uuid IS NULL OR entity_id = $3)
        ORDER BY created_at DESC
        LIMIT 200
        """,
        tenant_id,
        entity_type,
        entity_id,
    )
    return [dict(r) for r in rows]


# --- Conversion Analytics & 10-Question Founder Daily Revenue Briefing ---


async def conversion_metrics(tenant_id: UUID, *, include_simulated: bool = False) -> dict[str, Any]:
    """Separate metrics for every funnel stage (never counts a prospect as a customer or proposal as revenue)."""
    await exec_service._require_company_tenant(tenant_id)
    from . import service as growth_service

    prospects = await db.fetchval("SELECT count(*)::int FROM growth_companies WHERE tenant_id = $1", tenant_id)
    qualified = await db.fetchval(
        """
        SELECT count(*)::int FROM growth_pipeline_items
        WHERE tenant_id = $1 AND ($2::boolean OR is_simulated = false)
          AND stage IN ('qualified_lead', 'opportunity', 'proposal', 'negotiation', 'won')
        """,
        tenant_id,
        include_simulated,
    )
    won = await db.fetchval(
        """
        SELECT count(*)::int FROM growth_pipeline_items
        WHERE tenant_id = $1 AND ($2::boolean OR is_simulated = false) AND stage = 'won'
        """,
        tenant_id,
        include_simulated,
    )
    lost = await db.fetchval(
        """
        SELECT count(*)::int FROM growth_pipeline_items
        WHERE tenant_id = $1 AND ($2::boolean OR is_simulated = false) AND stage = 'lost'
        """,
        tenant_id,
        include_simulated,
    )
    proposals = await db.fetchval(
        """
        SELECT count(*)::int FROM growth_proposals
        WHERE tenant_id = $1 AND ($2::boolean OR is_simulated = false) AND status <> 'superseded'
        """,
        tenant_id,
        include_simulated,
    )
    quotations = await db.fetchval(
        """
        SELECT count(*)::int FROM growth_quotations
        WHERE tenant_id = $1 AND ($2::boolean OR is_simulated = false) AND status <> 'invalidated'
        """,
        tenant_id,
        include_simulated,
    )
    ev_rows = await db.fetch(
        """
        SELECT event_kind, lost_reason, count(*)::int AS cnt
        FROM growth_sales_events
        WHERE tenant_id = $1 AND ($2::boolean OR is_simulated = false)
        GROUP BY event_kind, lost_reason
        """,
        tenant_id,
        include_simulated,
    )
    ev_counts: dict[str, int] = {}
    lost_reasons: dict[str, int] = {}
    for r in ev_rows:
        ev_counts[r["event_kind"]] = ev_counts.get(r["event_kind"], 0) + r["cnt"]
        if r["event_kind"] == "lost" and r["lost_reason"]:
            lost_reasons[r["lost_reason"]] = lost_reasons.get(r["lost_reason"], 0) + r["cnt"]

    rev = await growth_service.revenue_summary(tenant_id, include_simulated=include_simulated)
    sent = ev_counts.get("outreach_sent", 0)
    replies = ev_counts.get("reply_received", 0)
    meetings = ev_counts.get("meeting_completed", 0)
    return {
        "scope": "all_including_simulated" if include_simulated else "actual_only",
        "prospects": prospects,
        "qualified_opportunities": qualified,
        "conversations": replies,
        "meetings": meetings,
        "proposals": proposals,
        "quotations": quotations,
        "won_contracts": won,
        "lost_contracts": lost,
        "booked_usd": rev["booked_usd"],
        "invoiced_usd": rev["invoiced_usd"],
        "collected_usd": rev["collected_usd"],
        "receivables_usd": rev["receivables_usd"],
        "gross_margin_pct": rev["gross_margin_pct"],
        "reply_rate_pct": round((replies / sent) * 100.0, 1) if sent > 0 else 0.0,
        "win_rate_pct": round((won / (won + lost)) * 100.0, 1) if (won + lost) > 0 else 0.0,
        "lost_reasons": lost_reasons,
        "event_counts": ev_counts,
        "email_oauth_status": email_service.oauth_status(),
    }


async def founder_daily_briefing_v2(tenant_id: UUID) -> dict[str, Any]:
    """CEO/CRO 10-question daily decision briefing grounded strictly in ACTUAL records."""
    await exec_service._require_company_tenant(tenant_id)
    from . import service as growth_service

    today = date.today()
    stale_cutoff = datetime.now(UTC) - timedelta(days=14)
    rev = await growth_service.revenue_summary(tenant_id, include_simulated=False)
    prof = await growth_service.profitability_report(tenant_id)
    metrics = await conversion_metrics(tenant_id, include_simulated=False)

    top_companies = [
        dict(r)
        for r in await db.fetch(
            """
            SELECT c.id, c.name, c.geography_bucket, c.verified_public_contact,
                   c.official_contact_channel, c.recommended_offer_key, c.qualification_status,
                   p.total_score_100, c.evidence_summary
            FROM growth_companies c
            LEFT JOIN LATERAL (
                SELECT total_score_100 FROM growth_pipeline_items pi
                WHERE pi.tenant_id = c.tenant_id AND pi.company_id = c.id AND pi.is_simulated = false
                ORDER BY pi.created_at DESC LIMIT 1
            ) p ON true
            WHERE c.tenant_id = $1
            ORDER BY COALESCE(p.total_score_100, 0) DESC, c.name ASC
            LIMIT 5
            """,
            tenant_id,
        )
    ]
    overdue_followups = [
        dict(r)
        for r in await db.fetch(
            """
            SELECT id, subject, follow_up_due_date, status
            FROM growth_outreach_drafts
            WHERE tenant_id = $1 AND is_simulated = false
              AND follow_up_due_date IS NOT NULL AND follow_up_due_date < $2
              AND status <> 'rejected'
            ORDER BY follow_up_due_date ASC LIMIT 10
            """,
            tenant_id,
            today,
        )
    ]
    replied = [
        dict(r)
        for r in await db.fetch(
            """
            SELECT e.id, co.name AS company_name, e.summary, e.customer_response, e.created_at
            FROM growth_sales_events e
            JOIN growth_companies co ON co.tenant_id = e.tenant_id AND co.id = e.company_id
            WHERE e.tenant_id = $1 AND e.is_simulated = false AND e.event_kind = 'reply_received'
            ORDER BY e.created_at DESC LIMIT 10
            """,
            tenant_id,
        )
    ]
    pending_proposals = [
        dict(r)
        for r in await db.fetch(
            """
            SELECT p.id, p.title, p.version_number, p.currency, p.net_amount,
                   p.gross_margin_pct, co.name AS company_name
            FROM growth_proposals p
            JOIN growth_companies co ON co.tenant_id = p.tenant_id AND co.id = p.company_id
            WHERE p.tenant_id = $1 AND p.is_simulated = false AND p.status IN ('draft', 'pending_approval')
            ORDER BY p.created_at ASC LIMIT 10
            """,
            tenant_id,
        )
    ]
    stalled = [
        dict(r)
        for r in await db.fetch(
            """
            SELECT id, title, stage, stalled_reason, updated_at
            FROM growth_pipeline_items
            WHERE tenant_id = $1 AND is_simulated = false
              AND stage IN ('qualified_lead', 'opportunity', 'proposal', 'negotiation')
              AND updated_at < $2
            ORDER BY updated_at ASC LIMIT 10
            """,
            tenant_id,
            stale_cutoff,
        )
    ]
    bad_margin_quotes = [
        dict(r)
        for r in await db.fetch(
            """
            SELECT q.id, q.public_id, q.currency, q.net_amount, q.gross_margin_pct, co.name AS company_name
            FROM growth_quotations q
            JOIN growth_companies co ON co.tenant_id = q.tenant_id AND co.id = q.company_id
            WHERE q.tenant_id = $1 AND q.is_simulated = false
              AND q.below_target_margin = true AND q.status NOT IN ('rejected', 'expired', 'invalidated')
            LIMIT 10
            """,
            tenant_id,
        )
    ]

    top_3: list[dict[str, str]] = []
    if rev["overdue_invoices"] > 0:
        top_3.append(
            {
                "priority": "1",
                "action": f"Collect {rev['overdue_invoices']} overdue invoice(s) (${rev['receivables_usd']:,.2f}).",
            }
        )
    if pending_proposals:
        p0 = pending_proposals[0]
        top_3.append(
            {
                "priority": "1",
                "action": f"Review proposal v{p0['version_number']}: {p0['title']}.",
            }
        )
    if replied:
        top_3.append({"priority": "1", "action": f"Respond to warm reply from {replied[0]['company_name']}."})
    if overdue_followups:
        top_3.append(
            {"priority": "2", "action": f"Follow up on overdue outreach: {overdue_followups[0]['subject']}."}
        )
    if len(top_3) < 3 and top_companies:
        top_3.append(
            {
                "priority": "2",
                "action": f"Identify verified decision-maker & review intro draft for {top_companies[0]['name']}.",
            }
        )
    if len(top_3) < 3 and email_service.oauth_status()["gmail"] != "configured":
        top_3.append(
            {
                "priority": "3",
                "action": "Connect company email OAuth (Gmail/Outlook) to unblock live approved outreach sending.",
            }
        )
    while len(top_3) < 3:
        top_3.append(
            {
                "priority": "3",
                "action": "Progress top Priority A prospect toward first discovery conversation (target ₹1,00,000).",
            }
        )

    return {
        "generated_at": datetime.now(UTC).isoformat(),
        "actual_revenue": rev,
        "metrics": metrics,
        "questions": {
            "q1_approach_today": [c["name"] for c in top_companies[:3]],
            "q2_strongest_evidence": [
                {
                    "name": c["name"],
                    "score": c["total_score_100"],
                    "contact": c["verified_public_contact"] or c["official_contact_channel"],
                }
                for c in top_companies[:5]
            ],
            "q3_best_commercial_potential": [
                c["name"] for c in top_companies if c["qualification_status"] == "priority_a"
            ][:5],
            "q4_overdue_follow_ups": overdue_followups,
            "q5_replied_prospects": replied,
            "q6_proposals_needing_review": pending_proposals,
            "q7_stalled_opportunities": stalled,
            "q8_margin_or_delivery_risks": {
                "below_target_offers": prof["below_target_offers"],
                "below_target_quotations": bad_margin_quotes,
            },
            "q9_payments_needing_attention": {
                "receivables_usd": rev["receivables_usd"],
                "overdue_invoices": rev["overdue_invoices"],
                "collected_usd": rev["collected_usd"],
            },
            "q10_top_three_founder_actions": top_3[:3],
        },
        "assumptions_and_missing_info": [
            "All figures exclude simulated records (actual_only).",
            "Proposals and quotations are NEVER counted as booked or collected revenue.",
            "Company email OAuth sending is BLOCKED until Gmail/Outlook/Composio credentials are set.",
        ],
    }
