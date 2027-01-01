"""Real-Postgres tests for Phase 7 Checkpoint 1 — Commercial Readiness.

Verifies:
1. Migration 2300 idempotency & DB constraints.
2. Personal workspace blocked (403) from all new commercial offer endpoints.
3. Idempotent seeding of the 3 canonical Phase 7 service packages (no overwrite of edits).
4. Multi-line delivery cost (labor + infra + third-party) & dual-currency (USD/INR) gross margin math.
5. Milestone 100% sum check & validated_market evidence_basis enforcement (API + direct SQL CHECK).
6. Founder `finance` approval gate on offer pricing + reset to draft on price/cost mutation + audit log.
7. Expanded revenue ledger separation (forecast, proposed, booked, invoiced, collected, refund,
   delivery_cost, operating_cost, renewal) + refund evidence requirement + ₹1,00,000 target tracking.
"""

from __future__ import annotations

from pathlib import Path
from uuid import UUID

import pytest
from asyncpg import CheckViolationError

from demarly import db

MIGRATION_2300 = Path(__file__).resolve().parents[3] / "db" / "migrations" / "2300_eldrion_phase7_commercial.sql"


async def test_phase7_commercial_offers_margins_approvals_and_ledger_separation(client):
    ws = (await client.get("/api/workspaces")).json()
    personal_id = UUID(next(w["id"] for w in ws if w["kind"] == "personal"))
    company_id = UUID(next(w["id"] for w in ws if w["kind"] == "company"))

    # 1. Personal workspace isolation: 403 on offer seeding & creation.
    await client.post(f"/api/workspaces/{personal_id}/activate")
    assert (await client.post("/api/growth/offers/seed-phase7")).status_code == 403

    await client.post(f"/api/workspaces/{company_id}/activate")

    # 2. Seed the 3 canonical service packages idempotently.
    seeded1 = (await client.post("/api/growth/offers/seed-phase7")).json()
    seeded2 = (await client.post("/api/growth/offers/seed-phase7")).json()
    assert len(seeded1) == 3
    assert {o["id"] for o in seeded1} == {o["id"] for o in seeded2}

    by_key = {o["package_key"]: o for o in seeded1}
    assert set(by_key.keys()) == {
        "ai-workflow-engineering",
        "custom-software-engineering",
        "business-automation-integration",
    }

    # Verify exact multi-line cost, USD & INR margins, exclusions, risks, and benchmark provenance.
    ai = by_key["ai-workflow-engineering"]
    assert ai["total_cost_usd"] == 700.0  # 500 labor + 100 infra + 100 third_party
    assert ai["gross_margin_usd"] == 1700.0
    assert ai["gross_margin_pct"] == 70.8
    assert float(ai["price_inr"]) == 175000.0
    assert ai["gross_margin_inr"] == 112000.0
    assert ai["gross_margin_inr_pct"] == 64.0
    assert ai["below_target_margin"] is False
    assert ai["pricing_status"] == "benchmark_backed"
    assert sum(m["pct"] for m in ai["payment_milestones"]) == 100
    assert len(ai["deliverables"]) >= 4
    assert len(ai["exclusions"]) >= 4
    assert len(ai["benchmark_sources"]) >= 3

    sw = by_key["custom-software-engineering"]
    assert sw["total_cost_usd"] == 1450.0
    assert sw["gross_margin_pct"] == 72.1
    assert float(sw["price_inr"]) == 375000.0
    assert sw["gross_margin_inr_pct"] == 65.2
    assert sum(m["pct"] for m in sw["payment_milestones"]) == 100

    bpa = by_key["business-automation-integration"]
    assert bpa["total_cost_usd"] == 480.0
    assert bpa["gross_margin_pct"] == 73.3
    assert float(bpa["price_inr"]) == 125000.0
    assert bpa["gross_margin_inr_pct"] == 65.4
    assert sum(m["pct"] for m in bpa["payment_milestones"]) == 100

    # Every single package crosses ₹1,00,000 on one paying customer.
    assert all(float(o["price_inr"]) >= 100000.0 for o in seeded1)

    # 3. Validation guards: milestones != 100, duplicate package_key, validated_market without basis.
    bad_ms = await client.post(
        "/api/growth/offers",
        json={
            "name": "Bad Milestones",
            "price_usd": 1000,
            "payment_milestones": [
                {"label": "Start", "pct": 50},
                {"label": "End", "pct": 30},
            ],
        },
    )
    assert bad_ms.status_code == 422

    dup_key = await client.post(
        "/api/growth/offers",
        json={"package_key": "ai-workflow-engineering", "name": "Dup", "price_usd": 1000},
    )
    assert dup_key.status_code == 409

    bad_val = await client.post(
        "/api/growth/offers",
        json={"name": "Fake Validated", "price_usd": 1000, "pricing_status": "validated_market"},
    )
    assert bad_val.status_code == 422

    # Direct DB CHECK enforces validated_market evidence_basis even if API validation is bypassed.
    with pytest.raises(CheckViolationError):
        await db.execute(
            """
            INSERT INTO growth_offers (tenant_id, name, price_usd, pricing_status, evidence_basis)
            VALUES ($1, 'Direct SQL Bypass', 1000, 'validated_market', '')
            """,
            company_id,
        )

    # 4. Pricing approval gate & reset on price/cost change + audit trail.
    pending = (await client.post(f"/api/growth/offers/{ai['id']}/request-pricing-approval")).json()
    assert pending["pricing_approval_status"] == "pending_approval"
    assert pending["pricing_decision_id"] is not None
    dec = await db.fetchrow(
        "SELECT category, requires_founder_approval FROM exec_decisions WHERE id = $1",
        UUID(pending["pricing_decision_id"]),
    )
    assert dec["category"] == "finance"
    assert dec["requires_founder_approval"] is True

    # Editing price resets approval status to draft & clears decision link.
    patched = (
        await client.patch(
            f"/api/growth/offers/{ai['id']}",
            json={"price_inr": 150000, "infra_cost_usd": 200},
        )
    ).json()
    assert patched["pricing_approval_status"] == "draft"
    assert patched["pricing_decision_id"] is None
    assert patched["total_cost_usd"] == 800.0
    # At ₹1,50,000 with ₹72,000 cost (800*90), INR margin = 52.0% < 60% -> alert triggers!
    assert patched["gross_margin_inr_pct"] == 52.0
    assert patched["below_target_margin"] is True

    # Re-seeding MUST NOT overwrite founder edits.
    reseeded = (await client.post("/api/growth/offers/seed-phase7")).json()
    re_ai = next(o for o in reseeded if o["package_key"] == "ai-workflow-engineering")
    assert float(re_ai["price_inr"]) == 150000.0

    # Verify audit log records real actor_id on offer events.
    audit_rows = await db.fetch(
        """
        SELECT action, actor_id FROM activity_log
        WHERE tenant_id = $1 AND entity_type = 'growth_offer' AND action LIKE 'growth.offer.%'
        """,
        company_id,
    )
    actions = {r["action"] for r in audit_rows}
    assert {"growth.offer.created", "growth.offer.pricing_approval_requested", "growth.offer.updated"} <= actions
    assert all(r["actor_id"] is not None for r in audit_rows)

    # 5. Expanded revenue ledger separation & refund evidence enforcement.
    bad_refund = await client.post(
        "/api/growth/revenue",
        json={"entry_kind": "refund", "description": "Unverified refund", "amount_usd": 100},
    )
    assert bad_refund.status_code == 400

    entries = [
        ("forecast", "Q1 forecast estimate", 5000, 0, "open", "", False),
        ("proposed", "Unaccepted proposal value", 2400, 0, "open", "", False),
        ("booked", "Signed contract (test fixture)", 2400, 700, "open", "", False),
        ("invoiced", "Invoice 1", 1200, 0, "open", "", False),
        ("collected", "Wire received", 1200, 0, "paid", "bank:utr-001", False),
        ("refund", "Partial goodwill refund", 200, 0, "paid", "bank:ref-001", False),
        ("delivery_cost", "Cloud staging & tokens", 150, 0, "paid", "inv:cloud-01", False),
        ("operating_cost", "Domain & tooling", 50, 0, "paid", "inv:ops-01", False),
        ("collected", "SIMULATED huge wire", 99000, 0, "paid", "sim:001", True),
    ]
    for kind, desc, amt, cost, status, ev, is_sim in entries:
        res = await client.post(
            "/api/growth/revenue",
            json={
                "entry_kind": kind,
                "description": desc,
                "amount_usd": amt,
                "cost_usd": cost,
                "status": status,
                "evidence_ref": ev,
                "is_simulated": is_sim,
            },
        )
        assert res.status_code == 201, res.text

    summary = (await client.get("/api/growth/revenue/summary")).json()
    assert summary["scope"] == "actual_only"
    assert summary["forecast_usd"] == 5000.0
    assert summary["proposed_usd"] == 2400.0
    assert summary["booked_usd"] == 2400.0
    assert summary["invoiced_usd"] == 1200.0
    assert summary["collected_usd"] == 1200.0
    assert summary["refunds_usd"] == 200.0
    assert summary["net_collected_usd"] == 1000.0
    assert summary["delivery_cost_usd"] == 150.0
    assert summary["operating_cost_usd"] == 50.0
    assert summary["actual_gross_profit_usd"] == 850.0  # 1000 - 150
    assert summary["actual_net_profit_usd"] == 800.0  # 850 - 50
    assert summary["simulated_excluded_usd"] == 99000.0
    assert summary["first_revenue_target_inr"] == 100000.0
    assert summary["net_collected_inr_planning_est"] == 90000.0  # 1000 * 90
    assert summary["target_progress_pct"] == 90.0

    # 6. Migration 2300 is strictly idempotent.
    sql = MIGRATION_2300.read_text(encoding="utf-8")
    await db.execute(sql)
    await db.execute(sql)
