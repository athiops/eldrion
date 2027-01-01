"""Business logic for Eldrion Growth, Market Intelligence & Revenue Pipeline.

Reuses existing `agents`, `dept_departments`, `dept_agent_assignments`, `exec_executives`,
`exec_decisions` (mandatory founder approval for `external_comms`), and `activity_log`.
Never fabricates companies, contacts, budgets, sales, payments, or revenue.
"""

from __future__ import annotations

import hashlib
import json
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
from .offers_catalog import FIRST_REVENUE_TARGET_INR, PHASE7_SERVICE_PACKAGES, PLANNING_INR_PER_USD
from .prospects_catalog import PHASE7_PROSPECTS
from .scoring import compute_freshness, score_prospect

STALE_DAYS = 90
_FX_INR_PER_USD = float(PLANNING_INR_PER_USD)


def _decorate_offer(row: Any) -> dict[str, Any]:
    """Compute multi-line cost, USD & INR gross margins, hourly rate, and margin alerts."""
    d = dict(row)
    price_usd = float(d["price_usd"])
    labor_cost_usd = float(d["estimated_cost_usd"])
    infra_cost_usd = float(d.get("infra_cost_usd") or 0)
    third_party_cost_usd = float(d.get("third_party_cost_usd") or 0)
    total_cost_usd = labor_cost_usd + infra_cost_usd + third_party_cost_usd
    hours = float(d.get("delivery_hours_est") or 0)
    target_m = float(d["target_margin_pct"])

    margin_usd = price_usd - total_cost_usd
    margin_pct = round((margin_usd / price_usd) * 100.0, 1) if price_usd > 0 else 0.0
    eff_hourly_usd = round(margin_usd / hours, 2) if hours > 0 else None

    price_inr_raw = d.get("price_inr")
    price_inr = float(price_inr_raw) if price_inr_raw is not None else None
    cost_inr_est = round(total_cost_usd * _FX_INR_PER_USD, 2)
    margin_inr: float | None = None
    margin_inr_pct: float | None = None
    eff_hourly_inr: float | None = None
    below_target_inr = False
    if price_inr is not None:
        margin_inr = round(price_inr - cost_inr_est, 2)
        margin_inr_pct = round((margin_inr / price_inr) * 100.0, 1) if price_inr > 0 else 0.0
        eff_hourly_inr = round(margin_inr / hours, 2) if hours > 0 else None
        below_target_inr = margin_inr_pct < target_m

    raw_milestones = d.get("payment_milestones")
    if isinstance(raw_milestones, str):
        try:
            d["payment_milestones"] = json.loads(raw_milestones)
        except ValueError:
            d["payment_milestones"] = []

    return {
        **d,
        "labor_cost_usd": round(labor_cost_usd, 2),
        "infra_cost_usd": round(infra_cost_usd, 2),
        "third_party_cost_usd": round(third_party_cost_usd, 2),
        "total_cost_usd": round(total_cost_usd, 2),
        "gross_margin_usd": round(margin_usd, 2),
        "gross_margin_pct": margin_pct,
        "effective_hourly_rate_usd": eff_hourly_usd,
        "estimated_cost_inr_planning": cost_inr_est,
        "gross_margin_inr": margin_inr,
        "gross_margin_inr_pct": margin_inr_pct,
        "effective_hourly_rate_inr": eff_hourly_inr,
        "fx_planning_inr_per_usd": _FX_INR_PER_USD,
        "below_target_margin": (margin_pct < target_m) or below_target_inr,
    }


def _serialize_milestones(milestones: list[Any] | None) -> str:
    if not milestones:
        return "[]"
    out = []
    for m in milestones:
        if isinstance(m, dict):
            out.append(
                {
                    "label": str(m["label"]).strip(),
                    "pct": float(m["pct"]),
                    "trigger": str(m.get("trigger", "")).strip(),
                }
            )
    return json.dumps(out)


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
        """
        SELECT o.*, d.status AS pricing_decision_status
        FROM growth_offers o
        LEFT JOIN exec_decisions d ON d.tenant_id = o.tenant_id AND d.id = o.pricing_decision_id
        WHERE o.tenant_id = $1
        ORDER BY o.created_at DESC
        LIMIT 100
        """,
        tenant_id,
    )
    return [_decorate_offer(r) for r in rows]


async def create_offer(tenant_id: UUID, user_id: UUID | None, data: dict[str, Any]) -> dict[str, Any]:
    await exec_service._require_company_tenant(tenant_id)
    milestones_json = _serialize_milestones(data.get("payment_milestones"))
    try:
        row = await db.fetchrow(
            """
            INSERT INTO growth_offers (
                tenant_id, package_key, service_category, name, description, target_segment,
                icp_summary, target_industries, company_size_fit, business_problem,
                buying_signals, customer_outcomes, deliverables, exclusions,
                billing_model, currency, price_usd, price_inr,
                estimated_cost_usd, infra_cost_usd, third_party_cost_usd,
                target_margin_pct, delivery_hours_est, timeline_weeks, payment_milestones,
                delivery_risks, differentiation, pricing_status, evidence_basis,
                benchmark_sources, requires_founder_approval
            )
            VALUES (
                $1, $2, $3, $4, $5, $6,
                $7, $8, $9, $10,
                $11, $12, $13, $14,
                $15, $16, $17, $18,
                $19, $20, $21,
                $22, $23, $24, $25::jsonb,
                $26, $27, $28, $29,
                $30, $31
            )
            RETURNING *
            """,
            tenant_id,
            (data.get("package_key") or "").strip(),
            data.get("service_category", "other"),
            data["name"].strip(),
            data.get("description", ""),
            data.get("target_segment", ""),
            data.get("icp_summary", ""),
            list(data.get("target_industries") or []),
            data.get("company_size_fit", ""),
            data.get("business_problem", ""),
            data.get("buying_signals", ""),
            data.get("customer_outcomes", ""),
            list(data.get("deliverables") or []),
            list(data.get("exclusions") or []),
            data["billing_model"],
            data.get("currency", "USD"),
            data["price_usd"],
            data.get("price_inr"),
            data["estimated_cost_usd"],
            data.get("infra_cost_usd", 0),
            data.get("third_party_cost_usd", 0),
            data.get("target_margin_pct", 60),
            data.get("delivery_hours_est", 0),
            data.get("timeline_weeks", 0),
            milestones_json,
            data.get("delivery_risks", ""),
            data.get("differentiation", ""),
            data.get("pricing_status", "estimate"),
            data.get("evidence_basis", ""),
            list(data.get("benchmark_sources") or []),
            bool(data.get("requires_founder_approval", True)),
        )
    except UniqueViolationError as exc:
        raise Conflict("An offer with this package_key already exists.", code="duplicate_offer_key") from exc
    except CheckViolationError as exc:
        raise BadRequest("Validated market pricing requires non-empty evidence_basis and valid costs.") from exc
    decorated = _decorate_offer(row)
    await log_activity(
        tenant_id,
        actor_type="user",
        actor_id=user_id,
        action="growth.offer.created",
        entity_type="growth_offer",
        entity_id=row["id"],
        details={
            "name": row["name"],
            "package_key": row["package_key"],
            "price_usd": float(row["price_usd"]),
            "price_inr": float(row["price_inr"]) if row["price_inr"] is not None else None,
            "total_cost_usd": decorated["total_cost_usd"],
            "gross_margin_pct": decorated["gross_margin_pct"],
            "pricing_status": row["pricing_status"],
        },
    )
    return decorated


async def seed_phase7_offers(tenant_id: UUID, user_id: UUID) -> list[dict[str, Any]]:
    """Idempotently seed the 3 canonical Phase 7 service packages without overwriting edited offers."""
    await exec_service._require_company_tenant(tenant_id)
    results: list[dict[str, Any]] = []
    for pkg in PHASE7_SERVICE_PACKAGES:
        existing = await db.fetchrow(
            "SELECT * FROM growth_offers WHERE tenant_id = $1 AND package_key = $2",
            tenant_id,
            pkg["package_key"],
        )
        if existing is not None:
            results.append(_decorate_offer(existing))
        else:
            results.append(await create_offer(tenant_id, user_id, dict(pkg)))
    return results


async def update_offer(
    tenant_id: UUID, user_id: UUID, offer_id: UUID, patch: dict[str, Any]
) -> dict[str, Any]:
    """Update an offer and reset pricing_approval_status to draft if price/cost/currency changes."""
    await exec_service._require_company_tenant(tenant_id)
    price_sensitive = any(
        k in patch
        for k in ("price_usd", "price_inr", "currency", "estimated_cost_usd", "infra_cost_usd", "third_party_cost_usd")
    )
    sets: list[str] = []
    args: list[Any] = [tenant_id, offer_id]
    scalar_cols = (
        "name", "description", "service_category", "currency", "price_usd", "price_inr",
        "estimated_cost_usd", "infra_cost_usd", "third_party_cost_usd", "target_margin_pct",
        "delivery_hours_est", "timeline_weeks", "deliverables", "exclusions",
        "delivery_risks", "differentiation", "pricing_status", "evidence_basis",
        "benchmark_sources", "status",
    )
    for col in scalar_cols:
        if col in patch:
            args.append(patch[col])
            sets.append(f"{col} = ${len(args)}")
    if "payment_milestones" in patch:
        args.append(_serialize_milestones(patch["payment_milestones"]))
        sets.append(f"payment_milestones = ${len(args)}::jsonb")
    if price_sensitive:
        sets.append("pricing_approval_status = 'draft'")
        sets.append("pricing_decision_id = NULL")
    if not sets:
        row = await db.fetchrow(
            "SELECT * FROM growth_offers WHERE tenant_id = $1 AND id = $2", tenant_id, offer_id
        )
    else:
        try:
            row = await db.fetchrow(
                f"UPDATE growth_offers SET {', '.join(sets)} WHERE tenant_id = $1 AND id = $2 RETURNING *",
                *args,
            )
        except CheckViolationError as exc:
            raise BadRequest("Offer update violates pricing evidence or non-negative cost constraints.") from exc
    if row is None:
        raise NotFound("Service offer not found.")
    decorated = _decorate_offer(row)
    await log_activity(
        tenant_id,
        actor_type="user",
        actor_id=user_id,
        action="growth.offer.updated",
        entity_type="growth_offer",
        entity_id=offer_id,
        details={
            "price_sensitive_reset": price_sensitive,
            "gross_margin_pct": decorated["gross_margin_pct"],
            "pricing_approval_status": row["pricing_approval_status"],
        },
    )
    return decorated


async def request_offer_pricing_approval(tenant_id: UUID, user_id: UUID, offer_id: UUID) -> dict[str, Any]:
    """Create a locked `finance` founder decision before finalizing offer pricing or discounts."""
    await exec_service.ensure_executive_office(tenant_id, user_id)
    offer = await db.fetchrow(
        "SELECT * FROM growth_offers WHERE tenant_id = $1 AND id = $2", tenant_id, offer_id
    )
    if offer is None:
        raise NotFound("Service offer not found.")
    decorated = _decorate_offer(offer)
    cfo_id = await db.fetchval(
        "SELECT id FROM exec_executives WHERE tenant_id = $1 AND role_key = 'cfo'", tenant_id
    )
    inr_line = (
        f"INR {float(offer['price_inr']):,.0f} (margin {decorated['gross_margin_inr_pct']}%)"
        if offer["price_inr"] is not None
        else "INR N/A"
    )
    decision = await exec_service.create_decision(
        tenant_id,
        user_id,
        {
            "requesting_executive_id": cfo_id,
            "category": "finance",
            "title": f"Approve service pricing: {offer['name'][:140]}",
            "summary": (
                f"USD ${float(offer['price_usd']):,.2f} (total cost ${decorated['total_cost_usd']:,.2f}, "
                f"margin {decorated['gross_margin_pct']}%) | {inr_line}. "
                f"Pricing status: {offer['pricing_status']}."
            ),
            "justification": (
                "Final commercial pricing, payment milestones, and margin floor require founder approval."
            ),
            "evidence_refs": [f"offer:{offer['id']}"],
            "assumptions": [offer["evidence_basis"][:400]] if offer["evidence_basis"] else [],
            "expected_benefits": "Enable compliant proposal generation with approved pricing floors.",
            "risks": offer["delivery_risks"][:400] or "Unvalidated willingness-to-pay or margin erosion.",
            "conflicting_positions": [],
            "required_action": "Approve or reject this service package pricing.",
            "requires_founder_approval": True,
        },
    )
    updated = await db.fetchrow(
        """
        UPDATE growth_offers
        SET pricing_decision_id = $3, pricing_approval_status = 'pending_approval'
        WHERE tenant_id = $1 AND id = $2
        RETURNING *
        """,
        tenant_id,
        offer_id,
        decision["id"],
    )
    await log_activity(
        tenant_id,
        actor_type="user",
        actor_id=user_id,
        action="growth.offer.pricing_approval_requested",
        entity_type="growth_offer",
        entity_id=offer_id,
        details={"decision_id": str(decision["id"])},
    )
    return {**_decorate_offer(updated), "pricing_decision_status": decision["status"]}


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
    sending_addr = ""
    if data.get("email_account_id"):
        acct = await db.fetchrow(
            "SELECT address, status FROM email_accounts WHERE tenant_id = $1 AND id = $2 AND status <> 'disconnected'",
            tenant_id,
            data["email_account_id"],
        )
        if acct is None:
            raise Forbidden(
                "Email account does not belong to this company workspace.", code="email_account_isolation"
            )
        sending_addr = acct["address"]
    try:
        row = await db.fetchrow(
            """
            INSERT INTO growth_outreach_drafts (
                tenant_id, pipeline_item_id, contact_id, email_account_id, email_thread_id,
                sending_account_address, recipient_channel, channel, subject, subject_hash,
                body_text, tone, follow_up_due_date, idempotency_key, status, created_by, is_simulated
            )
            VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10, $11, $12, $13, $14, 'draft', $15, $16)
            RETURNING *
            """,
            tenant_id,
            data.get("pipeline_item_id"),
            data.get("contact_id"),
            data.get("email_account_id"),
            data.get("email_thread_id"),
            sending_addr,
            data.get("recipient_channel", ""),
            data["channel"],
            data["subject"].strip(),
            sh,
            data["body_text"],
            data.get("tone", "professional"),
            data.get("follow_up_due_date"),
            (data.get("idempotency_key") or "").strip(),
            user_id,
            bool(data.get("is_simulated", False)),
        )
    except UniqueViolationError as exc:
        raise Conflict(
            "Duplicate outreach message or idempotency key already exists.", code="duplicate_outreach"
        ) from exc
    except ForeignKeyViolationError as exc:
        raise BadRequest("Referenced pipeline item, contact, or email thread not found.") from exc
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
    # Honest email OAuth check when linked to a non-local_test real provider account.
    if draft.get("email_account_id") and not draft.get("is_simulated"):
        from demarly.features.email_intel import service as email_service

        acct = await db.fetchrow(
            """
            SELECT provider, status, (length(oauth_secret_key) > 0) AS has_cred
            FROM email_accounts
            WHERE tenant_id = $1 AND id = $2
            """,
            tenant_id,
            draft["email_account_id"],
        )
        oauth = email_service.oauth_status()
        needs_oauth = (
            acct
            and acct["provider"] in ("gmail", "outlook")
            and oauth.get(acct["provider"]) != "configured"
            and not acct["has_cred"]
        )
        if needs_oauth:
            reason = f"Live {acct['provider']} OAuth credentials unconfigured — external send BLOCKED."
            await db.execute(
                "UPDATE growth_outreach_drafts SET send_blocked_reason = $3 WHERE tenant_id = $1 AND id = $2",
                tenant_id,
                draft_id,
                reason,
            )
            raise Forbidden(reason, code="email_oauth_blocked")
    updated = await db.fetchrow(
        """
        UPDATE growth_outreach_drafts
        SET status = 'sent', sent_at = now(), send_blocked_reason = ''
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
        raise BadRequest("Collected revenue and refund entries require verifiable evidence_ref.") from exc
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
    """Strictly separate actual vs simulated AND every Phase 7 financial category."""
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
    forecast = proposed = booked = invoiced = collected = refunds = 0.0
    delivery_cost = operating_cost = booked_cost_est = receivables = renewals_due = simulated_total = 0.0
    overdue_invoices = 0
    for r in rows:
        amt = float(r["amount_usd"])
        cost = float(r["cost_usd"])
        if r["is_simulated"]:
            simulated_total += amt
            if not include_simulated:
                continue
        kind = r["entry_kind"]
        if kind == "forecast":
            forecast += amt
        elif kind == "proposed":
            proposed += amt
        elif kind == "booked":
            booked += amt
            booked_cost_est += cost
        elif kind == "invoiced":
            invoiced += amt
            if r["status"] in ("open", "partial", "overdue"):
                receivables += amt
                if r["due_date"] and r["due_date"] < today:
                    overdue_invoices += 1
        elif kind == "collected":
            collected += amt
        elif kind == "refund":
            refunds += amt
        elif kind == "delivery_cost":
            delivery_cost += amt
        elif kind == "operating_cost":
            operating_cost += amt
        elif kind == "renewal" and r["status"] in ("open", "overdue"):
            renewals_due += amt

    net_collected = collected - refunds
    actual_gross_profit = net_collected - delivery_cost
    actual_net_profit = actual_gross_profit - operating_cost
    gross_margin_usd = booked - booked_cost_est
    gross_margin_pct = round((gross_margin_usd / booked) * 100.0, 1) if booked > 0 else 0.0
    target_inr = float(FIRST_REVENUE_TARGET_INR)
    net_collected_inr_est = round(net_collected * _FX_INR_PER_USD, 2)
    return {
        "scope": "all_including_simulated" if include_simulated else "actual_only",
        "forecast_usd": round(forecast, 2),
        "proposed_usd": round(proposed, 2),
        "booked_usd": round(booked, 2),
        "invoiced_usd": round(invoiced, 2),
        "collected_usd": round(collected, 2),
        "refunds_usd": round(refunds, 2),
        "net_collected_usd": round(net_collected, 2),
        "receivables_usd": round(receivables, 2),
        "overdue_invoices": overdue_invoices,
        "renewals_open_usd": round(renewals_due, 2),
        "estimated_cost_usd": round(booked_cost_est, 2),
        "delivery_cost_usd": round(delivery_cost, 2),
        "operating_cost_usd": round(operating_cost, 2),
        "gross_margin_usd": round(gross_margin_usd, 2),
        "gross_margin_pct": gross_margin_pct,
        "actual_gross_profit_usd": round(actual_gross_profit, 2),
        "actual_net_profit_usd": round(actual_net_profit, 2),
        "first_revenue_target_inr": target_inr,
        "net_collected_inr_planning_est": net_collected_inr_est,
        "target_progress_pct": round(min(100.0, (net_collected_inr_est / target_inr) * 100.0), 1)
        if target_inr > 0
        else 0.0,
        "fx_planning_inr_per_usd": _FX_INR_PER_USD,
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


async def _offer_margin_map(tenant_id: UUID) -> dict[str, dict[str, Any]]:
    offers = await list_offers(tenant_id)
    return {o["package_key"]: o for o in offers if o.get("package_key")}


async def score_company_prospect(
    tenant_id: UUID,
    user_id: UUID,
    company_id: UUID,
    *,
    reason: str = "Automated 10-factor scoring",
    recommended_next_action: str | None = None,
) -> dict[str, Any]:
    """Compute reproducible 10-factor score, persist breakdown & log qualification history."""
    await exec_service.ensure_executive_office(tenant_id, user_id)
    company = await db.fetchrow(
        "SELECT * FROM growth_companies WHERE tenant_id = $1 AND id = $2", tenant_id, company_id
    )
    if company is None:
        raise NotFound("Prospect company not found.")

    offer_map = await _offer_margin_map(tenant_id)
    offer = offer_map.get(company["recommended_offer_key"] or "")
    if offer and offer.get("gross_margin_inr_pct") is not None:
        margin_pct = float(offer["gross_margin_inr_pct"])
    elif offer:
        margin_pct = float(offer["gross_margin_pct"])
    else:
        margin_pct = None
    has_verified_budget = await db.fetchval(
        """
        SELECT EXISTS (
            SELECT 1 FROM growth_prospect_claims
            WHERE tenant_id = $1 AND company_id = $2
              AND claim_type = 'verified_fact' AND lower(statement) LIKE '%budget%'
              AND review_status = 'accepted'
        )
        """,
        tenant_id,
        company_id,
    )
    result = score_prospect(
        dict(company), offer_margin_pct=margin_pct, has_verified_budget=bool(has_verified_budget)
    )
    prev_status = company["qualification_status"] or "unqualified"
    new_status = result["qualification_status"]
    legacy = result["legacy_scores"]

    # Map qualification to initial pipeline stage only when creating a new row; preserve existing stage!
    pipe = await db.fetchrow(
        """
        SELECT id, stage, total_score_100, qualification_status
        FROM growth_pipeline_items
        WHERE tenant_id = $1 AND company_id = $2 AND is_simulated = false
        ORDER BY created_at DESC LIMIT 1
        """,
        tenant_id,
        company_id,
    )
    prev_score = pipe["total_score_100"] if pipe else None
    next_act = recommended_next_action or result["recommended_action"]

    if pipe is None:
        cro_id = await db.fetchval(
            "SELECT id FROM exec_executives WHERE tenant_id = $1 AND role_key = 'cro'", tenant_id
        )
        init_stage = (
            "qualified_lead"
            if (new_status in ("priority_a", "priority_b") and (company["evidence_summary"] or "").strip())
            else "target_company"
        )
        est_val = float(offer["price_usd"]) if offer else None
        est_cost = float(offer["total_cost_usd"]) if offer else None
        pipe = await db.fetchrow(
            """
            INSERT INTO growth_pipeline_items (
                tenant_id, public_id, stage, title, company_id, offer_id, owner_executive_id,
                fit_score, demand_score, budget_score, signal_score,
                confidence, evidence_summary, source_url, estimated_value_usd, estimated_cost_usd,
                recommended_next_action, last_verified_at, is_simulated,
                score_breakdown, qualification_status, missing_info,
                evidence_freshness_status, evidence_expiry_days, analyst_hypothesis,
                total_score_100, decision_maker_role, contact_channel
            )
            VALUES (
                $1, $2, $3, $4, $5, $6, $7,
                $8, $9, $10, $11,
                $12, $13, $14, $15, $16,
                $17, $18, false,
                $19::jsonb, $20, $21,
                $22, $23, $24,
                $25, $26, $27
            )
            RETURNING id, stage, total_score_100, qualification_status
            """,
            tenant_id,
            new_public_id("pip"),
            init_stage,
            f"{company['name']} - {offer['name'][:60] if offer else 'Prospect Evaluation'}",
            company_id,
            offer["id"] if offer else None,
            cro_id,
            legacy["fit_score"],
            legacy["demand_score"],
            legacy["budget_score"],
            legacy["signal_score"],
            company["confidence"],
            company["evidence_summary"],
            company["source_url"],
            est_val,
            est_cost,
            next_act,
            company["last_verified_at"],
            json.dumps(result),
            new_status,
            result["missing_info"],
            result["evidence_freshness_status"],
            company["evidence_expiry_days"],
            company["analyst_hypothesis"],
            result["total_score"],
            company["decision_maker_role"],
            company["official_contact_channel"],
        )
    else:
        # Preserve existing pipeline stage, commercial history & offer links!
        await db.execute(
            """
            UPDATE growth_pipeline_items
            SET fit_score = $3, demand_score = $4, budget_score = $5, signal_score = $6,
                score_breakdown = $7::jsonb, qualification_status = $8, missing_info = $9,
                evidence_freshness_status = $10, total_score_100 = $11,
                analyst_hypothesis = COALESCE(NULLIF(analyst_hypothesis, ''), $12),
                decision_maker_role = COALESCE(NULLIF(decision_maker_role, ''), $13),
                contact_channel = COALESCE(NULLIF(contact_channel, ''), $14)
            WHERE tenant_id = $1 AND id = $2
            """,
            tenant_id,
            pipe["id"],
            legacy["fit_score"],
            legacy["demand_score"],
            legacy["budget_score"],
            legacy["signal_score"],
            json.dumps(result),
            new_status,
            result["missing_info"],
            result["evidence_freshness_status"],
            result["total_score"],
            company["analyst_hypothesis"],
            company["decision_maker_role"],
            company["official_contact_channel"],
        )

    await db.execute(
        "UPDATE growth_companies SET qualification_status = $3 WHERE tenant_id = $1 AND id = $2",
        tenant_id,
        company_id,
        new_status,
    )
    if prev_status != new_status or prev_score != result["total_score"]:
        await db.execute(
            """
            INSERT INTO growth_qualification_history (
                tenant_id, company_id, pipeline_item_id, previous_status, new_status,
                previous_score, new_score, evidence_freshness_status, reason, changed_by
            )
            VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10)
            """,
            tenant_id,
            company_id,
            pipe["id"],
            prev_status,
            new_status,
            prev_score,
            result["total_score"],
            result["evidence_freshness_status"],
            reason[:400],
            user_id,
        )
    await log_activity(
        tenant_id,
        actor_type="user",
        actor_id=user_id,
        action="growth.prospect.scored",
        entity_type="growth_company",
        entity_id=company_id,
        details={
            "total_score": result["total_score"],
            "qualification_status": new_status,
            "freshness": result["evidence_freshness_status"],
        },
    )
    return {"company_id": str(company_id), "pipeline_item_id": str(pipe["id"]), **result}


async def seed_phase7_prospects(tenant_id: UUID, user_id: UUID) -> dict[str, Any]:
    """Idempotently seed the 30 real Phase 7 prospects, preserving Hiver & FunnelKit records."""
    await exec_service.ensure_executive_office(tenant_id, user_id)
    await bootstrap_growth_workforce(tenant_id, user_id)
    await seed_phase7_offers(tenant_id, user_id)

    created = 0
    preserved = 0
    scored_ids: list[str] = []
    now = datetime.now(UTC)

    for p in PHASE7_PROSPECTS:
        domain = _normalize_domain(p["website"])
        existing = await db.fetchrow(
            "SELECT * FROM growth_companies WHERE tenant_id = $1 AND normalized_domain = $2",
            tenant_id,
            domain,
        )
        if existing is None:
            row = await db.fetchrow(
                """
                INSERT INTO growth_companies (
                    tenant_id, name, website, normalized_domain, industry, country, location,
                    company_size, icp_fit_notes, source_url, data_provenance, confidence,
                    last_verified_at, company_description, geography_bucket,
                    official_contact_channel, verified_public_contact, contact_verification_status,
                    decision_maker_role, evidence_summary, analyst_hypothesis, growth_signals,
                    recommended_offer_key
                )
                VALUES (
                    $1, $2, $3, $4, $5, $6, $7,
                    $8, $9, $10, 'verified', $11,
                    $12, $13, $14,
                    $15, $16, $17,
                    $18, $19, $20, $21,
                    $22
                )
                RETURNING id
                """,
                tenant_id,
                p["name"],
                p["website"],
                domain,
                p["industry"],
                p["country"],
                p["location"],
                p["company_size"],
                p["icp_fit_notes"],
                p["source_url"],
                p["confidence"],
                now,
                p["company_description"],
                p["geography_bucket"],
                p["official_contact_channel"],
                p["verified_public_contact"],
                p["contact_verification_status"],
                p["decision_maker_role"],
                p["evidence_summary"],
                p["analyst_hypothesis"],
                p["growth_signals"],
                p["recommended_offer_key"],
            )
            company_id = row["id"]
            created += 1
            # Record initial public verified_fact claim cleanly linked to source_url.
            await db.execute(
                """
                INSERT INTO growth_prospect_claims (
                    tenant_id, company_id, agent_name, role_key, claim_type,
                    statement, source_url, confidence, review_status, evidence_timestamp
                )
                VALUES ($1, $2, 'Market Research Agent', 'cmo', 'verified_fact', $3, $4, $5, 'accepted', $6)
                """,
                tenant_id,
                company_id,
                p["evidence_summary"][:1500],
                p["source_url"],
                p["confidence"],
                now,
            )
        else:
            # STRICT preservation: only populate EMPTY enrichment fields; never overwrite history/edits!
            company_id = existing["id"]
            preserved += 1
            await db.execute(
                """
                UPDATE growth_companies
                SET company_description = COALESCE(NULLIF(company_description, ''), $3),
                    geography_bucket = CASE WHEN geography_bucket = 'other' THEN $4 ELSE geography_bucket END,
                    official_contact_channel = COALESCE(NULLIF(official_contact_channel, ''), $5),
                    verified_public_contact = COALESCE(NULLIF(verified_public_contact, ''), $6),
                    contact_verification_status = CASE
                        WHEN contact_verification_status = 'unverified' THEN $7
                        ELSE contact_verification_status END,
                    decision_maker_role = COALESCE(NULLIF(decision_maker_role, ''), $8),
                    evidence_summary = COALESCE(NULLIF(evidence_summary, ''), $9),
                    analyst_hypothesis = COALESCE(NULLIF(analyst_hypothesis, ''), $10),
                    growth_signals = COALESCE(NULLIF(growth_signals, ''), $11),
                    recommended_offer_key = COALESCE(NULLIF(recommended_offer_key, ''), $12),
                    company_size = COALESCE(NULLIF(company_size, ''), $13),
                    last_verified_at = COALESCE(last_verified_at, $14)
                WHERE tenant_id = $1 AND id = $2
                """,
                tenant_id,
                company_id,
                p["company_description"],
                p["geography_bucket"],
                p["official_contact_channel"],
                p["verified_public_contact"],
                p["contact_verification_status"],
                p["decision_maker_role"],
                p["evidence_summary"],
                p["analyst_hypothesis"],
                p["growth_signals"],
                p["recommended_offer_key"],
                p["company_size"],
                now,
            )

        await score_company_prospect(
            tenant_id,
            user_id,
            company_id,
            reason="Phase 7 Checkpoint 2 seed & 10-factor scoring",
            recommended_next_action=p["recommended_next_action"],
        )
        scored_ids.append(str(company_id))

    await log_activity(
        tenant_id,
        actor_type="user",
        actor_id=user_id,
        action="growth.prospects.seeded_phase7",
        entity_type="growth_pipeline",
        entity_id=None,
        details={"total": len(PHASE7_PROSPECTS), "created": created, "preserved": preserved},
    )
    return {
        "total_catalog": len(PHASE7_PROSPECTS),
        "created": created,
        "preserved": preserved,
        "company_ids": scored_ids,
    }


async def refresh_prospect_evidence(
    tenant_id: UUID, user_id: UUID, company_id: UUID, patch: dict[str, Any]
) -> dict[str, Any]:
    await exec_service._require_company_tenant(tenant_id)
    reason = str(patch.pop("reason", "Manual evidence refresh"))
    sets: list[str] = ["last_verified_at = now()"]
    args: list[Any] = [tenant_id, company_id]
    allowed = (
        "evidence_summary", "analyst_hypothesis", "source_url", "growth_signals",
        "official_contact_channel", "verified_public_contact", "contact_verification_status",
        "decision_maker_role", "recommended_offer_key", "confidence", "evidence_expiry_days",
    )
    for col in allowed:
        if col in patch:
            args.append(patch[col])
            sets.append(f"{col} = ${len(args)}")
    row = await db.fetchrow(
        f"UPDATE growth_companies SET {', '.join(sets)} WHERE tenant_id = $1 AND id = $2 RETURNING *",
        *args,
    )
    if row is None:
        raise NotFound("Prospect company not found.")
    scored = await score_company_prospect(
        tenant_id,
        user_id,
        company_id,
        reason=reason,
        recommended_next_action=patch.get("recommended_next_action"),
    )
    await log_activity(
        tenant_id,
        actor_type="user",
        actor_id=user_id,
        action="growth.prospect.refreshed",
        entity_type="growth_company",
        entity_id=company_id,
        details={"reason": reason[:200], "new_score": scored["total_score"]},
    )
    return {"company": dict(row), "scoring": scored}


async def list_prospect_intelligence(
    tenant_id: UUID,
    *,
    geography: str | None = None,
    industry: str | None = None,
    qualification: str | None = None,
    offer_key: str | None = None,
    min_score: int | None = None,
    search: str | None = None,
    sort_by: str = "score_desc",
) -> dict[str, Any]:
    """Filterable, sortable Prospect Intelligence feed with freshness, offer margins & workforce status."""
    await exec_service._require_company_tenant(tenant_id)
    offer_map = await _offer_margin_map(tenant_id)
    rows = await db.fetch(
        """
        SELECT c.*,
               p.id AS pipeline_item_id,
               p.stage AS pipeline_stage,
               p.total_score_100,
               p.score_breakdown,
               p.missing_info,
               p.evidence_freshness_status,
               p.recommended_next_action,
               p.is_simulated,
               (SELECT count(*)::int FROM growth_prospect_claims cl
                WHERE cl.tenant_id = c.tenant_id AND cl.company_id = c.id) AS claims_count,
               (SELECT count(*)::int FROM growth_prospect_claims cl
                WHERE cl.tenant_id = c.tenant_id AND cl.company_id = c.id
                  AND cl.review_status = 'conflicting') AS conflicts_count,
               (SELECT r.execution_mode FROM growth_prospect_research_runs r
                WHERE r.tenant_id = c.tenant_id AND r.company_id = c.id
                ORDER BY r.created_at DESC LIMIT 1) AS latest_execution_mode
        FROM growth_companies c
        LEFT JOIN LATERAL (
            SELECT * FROM growth_pipeline_items pi
            WHERE pi.tenant_id = c.tenant_id AND pi.company_id = c.id AND pi.is_simulated = false
            ORDER BY pi.created_at DESC LIMIT 1
        ) p ON true
        WHERE c.tenant_id = $1
        ORDER BY COALESCE(p.total_score_100, 0) DESC, c.name ASC
        LIMIT 200
        """,
        tenant_id,
    )
    items: list[dict[str, Any]] = []
    q_geo = (geography or "").strip().lower()
    q_ind = (industry or "").strip().lower()
    q_qual = (qualification or "").strip().lower()
    q_off = (offer_key or "").strip().lower()
    q_srch = (search or "").strip().lower()
    now = datetime.now(UTC)

    for r in rows:
        d = dict(r)
        if isinstance(d.get("score_breakdown"), str):
            try:
                d["score_breakdown"] = json.loads(d["score_breakdown"])
            except ValueError:
                d["score_breakdown"] = {}
        freshness, age_days = compute_freshness(
            d.get("last_verified_at"),
            has_source_url=bool((d.get("source_url") or "").strip()),
            expiry_days=int(d.get("evidence_expiry_days") or 90),
            now=now,
        )
        d["evidence_freshness_status"] = freshness
        d["evidence_age_days"] = age_days
        offer = offer_map.get(d.get("recommended_offer_key") or "")
        d["recommended_offer_name"] = offer["name"] if offer else None
        d["recommended_offer_price_inr"] = float(offer["price_inr"]) if (offer and offer.get("price_inr")) else None
        d["recommended_offer_margin_inr_pct"] = offer.get("gross_margin_inr_pct") if offer else None

        score_val = int(d["total_score_100"] or 0)
        if q_geo and d["geography_bucket"] != q_geo:
            continue
        if q_ind and q_ind not in (d["industry"] or "").lower():
            continue
        if q_qual and d["qualification_status"] != q_qual:
            continue
        if q_off and (d["recommended_offer_key"] or "").lower() != q_off:
            continue
        if min_score is not None and score_val < min_score:
            continue
        if q_srch:
            hay = f"{d['name']} {d['location']} {d['industry']} {d['evidence_summary']}".lower()
            if q_srch not in hay:
                continue
        items.append(d)

    if sort_by == "name_asc":
        items.sort(key=lambda x: x["name"].lower())
    elif sort_by == "score_asc":
        items.sort(key=lambda x: int(x.get("total_score_100") or 0))
    elif sort_by == "freshness_oldest":
        items.sort(key=lambda x: x.get("evidence_age_days") or -1, reverse=True)
    else:
        items.sort(key=lambda x: (-int(x.get("total_score_100") or 0), x["name"].lower()))

    counts_by_geo: dict[str, int] = {}
    counts_by_qual: dict[str, int] = {}
    for x in items:
        counts_by_geo[x["geography_bucket"]] = counts_by_geo.get(x["geography_bucket"], 0) + 1
        counts_by_qual[x["qualification_status"]] = counts_by_qual.get(x["qualification_status"], 0) + 1

    return {
        "total": len(items),
        "counts_by_geography": counts_by_geo,
        "counts_by_qualification": counts_by_qual,
        "stale_count": sum(1 for x in items if x["evidence_freshness_status"] in ("stale", "missing")),
        "verified_contacts_count": sum(1 for x in items if x["contact_verification_status"] == "verified"),
        "items": items,
    }
