"""Real-Postgres acceptance tests for Phase 7 Checkpoint 6 — Acquisition Dossiers & Delivery Pack.

Verifies:
1. Personal workspace blocked (403) on all Checkpoint 6 routes.
2. Exact 5 revalidated dossiers (FunnelKit #1 primary, Hiver & Rocketlane secondary,
   Maxim AI & Hevo Data deferred with honest rationale).
3. Idempotent seeding creates 3 tailored DRAFT proposals (`is_simulated=False`, `status='draft'`,
   ZERO emails sent, ZERO won deals, ZERO revenue collected!).
4. 14-step First-Customer Delivery Readiness Playbook complete.
5. `GET /api/growth/revenue-execution` separates Actual vs Forecast vs Target vs Blocked Actions
   and excludes simulated revenue completely.
"""

from __future__ import annotations

from uuid import UUID


async def test_checkpoint6_dossiers_draft_proposals_delivery_and_target_plan(client):
    ws = (await client.get("/api/workspaces")).json()
    personal_id = UUID(next(w["id"] for w in ws if w["kind"] == "personal"))
    company_id = UUID(next(w["id"] for w in ws if w["kind"] == "company"))

    # 1. Personal workspace isolation: 403 on all CP6 endpoints.
    await client.post(f"/api/workspaces/{personal_id}/activate")
    assert (await client.get("/api/growth/acquisition-dossiers")).status_code == 403
    assert (await client.post("/api/growth/acquisition-dossiers/seed")).status_code == 403
    assert (await client.get("/api/growth/revenue-execution")).status_code == 403

    await client.post(f"/api/workspaces/{company_id}/activate")

    # 2. Verify pack structure & honest disposition (NOT blindly chasing highest score!).
    pack = (await client.get("/api/growth/acquisition-dossiers")).json()
    assert pack["recommended_first_prospect"] == "FunnelKit"
    assert pack["secondary_opportunities"] == ["Hiver", "Rocketlane"]
    assert len(pack["dossiers"]) == 5
    assert len(pack["comparison_matrix"]) == 5
    assert len(pack["tailored_proposal_templates"]) == 3
    assert len(pack["delivery_readiness_playbook"]) == 14
    by_name = {d["company_name"]: d for d in pack["dossiers"]}
    assert by_name["Maxim AI"]["disposition"] == "defer_partner"
    assert by_name["Hevo Data"]["disposition"] == "defer_backlog"
    assert all(d["verified_facts"] and d["unknowns"] and d["eldrion_hypotheses"] for d in pack["dossiers"])

    # 3. Seed twice — strictly idempotent, creates 3 DRAFT proposals, ZERO sends/revenue!
    s1 = (await client.post("/api/growth/acquisition-dossiers/seed")).json()
    assert s1["dossiers_updated"] == 5
    assert s1["proposals_created"] == 3
    assert s1["external_emails_sent"] == 0
    assert s1["revenue_recorded_inr"] == 0

    s2 = (await client.post("/api/growth/acquisition-dossiers/seed")).json()
    assert s2["proposals_created"] == 0
    assert s2["proposals_existing"] == 3

    props = (await client.get("/api/growth/proposals")).json()
    assert len(props) == 3
    assert all(p["status"] == "draft" and p["is_simulated"] is False for p in props)

    # 4. Record simulated booked/forecast revenue — MUST stay excluded from Actual totals!
    await client.post(
        "/api/growth/revenue",
        json={
            "entry_kind": "collected",
            "description": "SIMULATED demo cash",
            "amount_usd": 50000,
            "status": "paid",
            "evidence_ref": "sim:cp6-001",
            "is_simulated": True,
        },
    )
    overview = (await client.get("/api/growth/revenue-execution")).json()
    assert overview["actual_vs_target"]["target_collected_inr"] == 100000.0
    assert overview["actual_vs_target"]["actual_collected_usd"] == 0.0
    assert overview["actual_vs_target"]["remaining_gap_inr"] == 100000.0
    assert overview["simulated_excluded_usd"] == 50000.0
    assert overview["funnel_actual_only"]["research_prospects"] == 30
    assert overview["funnel_actual_only"]["contacted_prospects"] == 0
    assert overview["funnel_actual_only"]["won_deals"] == 0
    assert overview["funnel_actual_only"]["proposals_submitted"] == 0
    assert overview["funnel_actual_only"]["draft_proposals_total"] == 3
    assert len(overview["blocked_actions"]) >= 1
    assert overview["daily_acquisition_plan"]["q1_pursue_today"].startswith("FunnelKit")
