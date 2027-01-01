"""Real-Postgres Phase 6 Revenue Engine & Stage 3 Commercial Acceptance tests.

Demonstrates:
1. Actual vs simulated strict separation across pipeline, outreach, revenue ledger & founder brief.
2. Evidence-backed service offer profitability (gross margin %, effective hourly rate, below-target alert).
3. Customer retention & renewal health tracking.
4. Stage 3 real-company prospect-to-approved-outreach workflow using Hiver (https://hiverhq.com),
   verified from permitted public web sources — ZERO fabricated personal emails, budgets, or interest!
5. Migration 2200 idempotency.
"""

from __future__ import annotations

from datetime import date, timedelta
from pathlib import Path
from uuid import UUID

from demarly import db

MIGRATION_2200 = Path(__file__).resolve().parents[3] / "db" / "migrations" / "2200_eldrion_phase6_revenue.sql"


async def test_phase6_profitability_retention_actual_vs_simulated_and_hiver_workflow(client):
    ws = (await client.get("/api/workspaces")).json()
    company_id = UUID(next(w["id"] for w in ws if w["kind"] == "company"))
    await client.post(f"/api/workspaces/{company_id}/activate")

    # 1. Evidence-backed offers: one healthy margin, one below target margin warning.
    pilot_offer = (
        await client.post(
            "/api/growth/offers",
            json={
                "name": "AI Workflow Governance & Reliability Audit",
                "billing_model": "milestone",
                "price_usd": 6000,
                "estimated_cost_usd": 1800,
                "target_margin_pct": 65,
                "delivery_hours_est": 28,
                "evidence_basis": "Scoped architecture, prompt-injection & multi-tenant audit deliverable",
            },
        )
    ).json()
    assert pilot_offer["gross_margin_usd"] == 4200.0
    assert pilot_offer["gross_margin_pct"] == 70.0
    assert pilot_offer["effective_hourly_rate_usd"] == 150.0
    assert pilot_offer["below_target_margin"] is False

    low_margin = (
        await client.post(
            "/api/growth/offers",
            json={
                "name": "Low Margin Custom Sprint",
                "price_usd": 2000,
                "estimated_cost_usd": 1400,
                "target_margin_pct": 60,
                "delivery_hours_est": 20,
            },
        )
    ).json()
    assert low_margin["below_target_margin"] is True

    # 2. Stage 3 REAL company prospect (publicly verified facts ONLY — zero fabricated email/interest!).
    hiver = (
        await client.post(
            "/api/growth/companies",
            json={
                "name": "Hiver",
                "website": "https://hiverhq.com",
                "industry": "B2B SaaS / AI Customer Service",
                "country": "India",
                "location": "Bengaluru, India (US corporate presence: San Jose, CA)",
                "icp_fit_notes": (
                    "Builds AI Agents and omnichannel workflow automation; actively hiring AI/backend engineers."
                ),
                "source_url": "https://hiverhq.com/careers",
                "data_provenance": "verified",
                "confidence": "high",
            },
        )
    ).json()
    assert hiver["normalized_domain"] == "hiverhq.com"

    # Real prospect pipeline entry (no fabricated budget or customer interest claim!).
    real_opp = (
        await client.post(
            "/api/growth/pipeline",
            json={
                "title": "Hiver — AI Agent Governance Audit Opportunity (Cold Prospect)",
                "stage": "qualified_lead",
                "company_id": hiver["id"],
                "offer_id": pilot_offer["id"],
                "fit_score": 21,
                "demand_score": 16,
                "budget_score": 12,
                "signal_score": 14,
                "confidence": "medium",
                "evidence_summary": (
                    "Publicly verified AI customer-service agent roadmap & active Bengaluru engineering hiring "
                    "at https://hiverhq.com/careers. No buying interest confirmed yet."
                ),
                "source_url": "https://hiverhq.com/careers",
                "estimated_value_usd": 6000,
                "estimated_cost_usd": 1800,
                "recommended_next_action": "Founder identifies verified public contact and reviews cold intro draft.",
                "is_simulated": False,
            },
        )
    ).json()
    assert real_opp["is_simulated"] is False

    # Prepare founder-gated outreach draft (never sent without approval!).
    draft = (
        await client.post(
            "/api/growth/outreach",
            json={
                "pipeline_item_id": real_opp["id"],
                "channel": "email",
                "subject": "AI Agent Governance & Reliability Audit for Hiver",
                "body_text": (
                    "Hello Hiver Engineering Team — noting your public focus on AI Agents and shared inbox "
                    "automation, we offer a fixed-scope governance and prompt-injection audit. Happy to share "
                    "our sample methodology if relevant. (No fabricated claims.)"
                ),
                "is_simulated": False,
            },
        )
    ).json()
    assert (await client.post(f"/api/growth/outreach/{draft['id']}/send")).status_code == 403
    submitted = (await client.post(f"/api/growth/outreach/{draft['id']}/submit-approval")).json()
    assert submitted["status"] == "pending_approval"

    # 3. Record a SIMULATED sales outcome — MUST stay strictly excluded from actual revenue & founder brief!
    await client.post(
        "/api/growth/revenue",
        json={
            "entry_kind": "booked",
            "description": "SIMULATED demo contract",
            "amount_usd": 99000,
            "cost_usd": 10000,
            "status": "open",
            "is_simulated": True,
        },
    )
    actual_rev = (await client.get("/api/growth/revenue/summary")).json()
    assert actual_rev["scope"] == "actual_only"
    assert actual_rev["booked_usd"] == 0.0
    assert actual_rev["simulated_excluded_usd"] == 99000.0

    incl_sim = (await client.get("/api/growth/revenue/summary?include_simulated=true")).json()
    assert incl_sim["booked_usd"] == 99000.0

    # 4. Retention & renewal tracking: non-simulated MUST require evidence_ref (R2 fix)!
    bad_ret = await client.post(
        "/api/growth/retention",
        json={
            "company_id": hiver["id"],
            "contract_value_usd": 6000,
            "is_simulated": False,
        },
    )
    assert bad_ret.status_code == 400

    # Simulated pipeline item MUST be excluded from cro-dashboard by default (R1 fix)!
    await client.post(
        "/api/growth/pipeline",
        json={
            "title": "SIMULATED Deal",
            "stage": "qualified_lead",
            "evidence_summary": "Demo fixture only",
            "estimated_value_usd": 50000,
            "is_simulated": True,
        },
    )
    cro_actual = (await client.get("/api/growth/cro-dashboard")).json()
    assert cro_actual["pipeline_value_usd"] == 6000.0
    cro_all = (await client.get("/api/growth/cro-dashboard?include_simulated=true")).json()
    assert cro_all["pipeline_value_usd"] == 56000.0

    # Simulated outreach approval title MUST be prefixed [SIMULATED] (R4 fix)!
    sim_draft = (
        await client.post(
            "/api/growth/outreach",
            json={
                "channel": "email",
                "subject": "Demo outreach",
                "body_text": "Simulated outreach test body.",
                "is_simulated": True,
            },
        )
    ).json()
    sim_sub = (await client.post(f"/api/growth/outreach/{sim_draft['id']}/submit-approval")).json()
    dec_title = await db.fetchval("SELECT title FROM exec_decisions WHERE id = $1", UUID(sim_sub["decision_id"]))
    assert dec_title.startswith("[SIMULATED] ")

    # Retention marked simulated so we never claim real paying customers!
    soon = (date.today() + timedelta(days=10)).isoformat()
    ret = (
        await client.post(
            "/api/growth/retention",
            json={
                "company_id": hiver["id"],
                "offer_id": pilot_offer["id"],
                "contract_value_usd": 6000,
                "billing_cycle": "milestone",
                "renewal_date": soon,
                "health_status": "healthy",
                "evidence_ref": "simulated-test-only",
                "is_simulated": True,
            },
        )
    ).json()
    assert ret["is_simulated"] is True
    assert (await client.get("/api/growth/retention")).json() == []
    assert len((await client.get("/api/growth/retention?include_simulated=true")).json()) == 1

    # 5. Founder Revenue Brief excludes simulated totals, surfaces pending Hiver approval & low-margin warning!
    brief = (await client.get("/api/growth/founder-brief")).json()
    assert brief["actual_revenue"]["booked_usd"] == 0.0
    assert brief["below_target_offers_count"] == 1
    titles = " | ".join(a["title"] for a in brief["ranked_actions"])
    assert "Hiver" in titles
    assert "Low Margin Custom Sprint" in titles

    # 6. Founder approves outreach draft (still NOT claimed sent externally without live mailbox credentials!).
    await client.post(
        f"/api/executives/decisions/{submitted['decision_id']}/decide",
        json={"decision": "approved", "founder_rationale": "Draft verified truthful; ready when mailbox connected."},
    )
    prof = (await client.get("/api/growth/profitability")).json()
    assert prof["total_actual_pipeline_margin_usd"] == 4200.0

    # 7. Migration 2200 is strictly idempotent.
    sql = MIGRATION_2200.read_text(encoding="utf-8")
    await db.execute(sql)
    await db.execute(sql)
