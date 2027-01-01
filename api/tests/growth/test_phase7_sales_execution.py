"""Real-Postgres acceptance tests for Phase 7 Checkpoint 3 — Sales Execution & Customer Conversion.

Uses clearly labelled `is_simulated=True` fixtures for lifecycle tests (NEVER claims real customer
acquisition, sent emails, contracts, or collected revenue).
"""

from __future__ import annotations

from datetime import date, timedelta
from pathlib import Path
from uuid import UUID

import pytest
from asyncpg import RaiseError

from demarly import db

MIGRATION_2500 = (
    Path(__file__).resolve().parents[3] / "db" / "migrations" / "2500_eldrion_phase7_sales_execution.sql"
)


async def test_phase7_sales_execution_full_lifecycle_and_security(client):
    ws = (await client.get("/api/workspaces")).json()
    personal_id = UUID(next(w["id"] for w in ws if w["kind"] == "personal"))
    company_id = UUID(next(w["id"] for w in ws if w["kind"] == "company"))

    # 1. Connect a personal email account in Personal workspace (must NEVER be usable from Company!).
    await client.post(f"/api/workspaces/{personal_id}/activate")
    personal_acct = (
        await client.post(
            "/api/email/accounts",
            json={"provider": "local_test", "address": "founder.personal@example.com"},
        )
    ).json()
    # Personal workspace blocked from all Checkpoint 3 sales endpoints.
    assert (await client.get("/api/growth/proposals")).status_code == 403
    assert (await client.get("/api/growth/quotations")).status_code == 403
    assert (await client.get("/api/growth/conversion-metrics")).status_code == 403
    assert (await client.get("/api/growth/daily-briefing")).status_code == 403

    # 2. Switch to Company workspace and seed canonical offers + simulated test prospect.
    await client.post(f"/api/workspaces/{company_id}/activate")
    offers = (await client.post("/api/growth/offers/seed-phase7")).json()
    ai_offer = next(o for o in offers if o["package_key"] == "ai-workflow-engineering")

    sim_co = (
        await client.post(
            "/api/growth/companies",
            json={
                "name": "SIMULATED Test Prospect Pvt Ltd",
                "website": "https://sim-prospect.example.com",
                "industry": "B2B SaaS",
                "country": "India",
                "source_url": "https://sim-prospect.example.com",
                "confidence": "medium",
            },
        )
    ).json()
    sim_pipe = (
        await client.post(
            "/api/growth/pipeline",
            json={
                "title": "SIMULATED AI Workflow Deal",
                "stage": "qualified_lead",
                "company_id": sim_co["id"],
                "offer_id": ai_offer["id"],
                "evidence_summary": "Simulated lifecycle test fixture only.",
                "estimated_value_usd": 2400,
                "is_simulated": True,
            },
        )
    ).json()

    # 3. Versioned proposal generation, unapproved delivery block, revision supersede, approve & deliver.
    v1 = (
        await client.post(
            "/api/growth/proposals",
            json={
                "company_id": sim_co["id"],
                "pipeline_item_id": sim_pipe["id"],
                "offer_id": ai_offer["id"],
                "title": "SIMULATED AI Pilot Proposal",
                "currency": "INR",
                "is_simulated": True,
            },
        )
    ).json()
    assert v1["version_number"] == 1
    assert float(v1["net_amount"]) == 175000.0
    assert float(v1["gross_margin_pct"]) == 64.0
    assert (await client.post(f"/api/growth/proposals/{v1['id']}/deliver")).status_code == 403

    v2 = (
        await client.post(
            "/api/growth/proposals",
            json={
                "company_id": sim_co["id"],
                "pipeline_item_id": sim_pipe["id"],
                "offer_id": ai_offer["id"],
                "proposal_group_id": v1["proposal_group_id"],
                "title": "SIMULATED AI Pilot Proposal (Revised Scope)",
                "currency": "INR",
                "discount_pct": 5,
                "change_summary": "Applied 5% early-pilot discount pending founder sign-off.",
                "is_simulated": True,
            },
        )
    ).json()
    assert v2["version_number"] == 2
    assert float(v2["net_amount"]) == 166250.0
    v1_status = await db.fetchval("SELECT status FROM growth_proposals WHERE id = $1", UUID(v1["id"]))
    assert v1_status == "superseded"

    sub_p = (await client.post(f"/api/growth/proposals/{v2['id']}/submit-approval")).json()
    assert sub_p["status"] == "pending_approval"
    await client.post(
        f"/api/executives/decisions/{sub_p['decision_id']}/decide",
        json={"decision": "approved", "founder_rationale": "Simulated test approval."},
    )
    deliv = (await client.post(f"/api/growth/proposals/{v2['id']}/deliver")).json()
    assert deliv["status"] == "delivered"

    # 4. Quotation math & approval invalidation on pricing/discount change.
    qt = (
        await client.post(
            "/api/growth/quotations",
            json={
                "company_id": sim_co["id"],
                "proposal_id": v2["id"],
                "offer_id": ai_offer["id"],
                "currency": "INR",
                "subtotal_amount": 175000,
                "discount_pct": 10,
                "labor_cost_usd": 500,
                "infra_cost_usd": 100,
                "third_party_cost_usd": 100,
                "is_simulated": True,
            },
        )
    ).json()
    assert float(qt["discount_amount"]) == 17500.0
    assert float(qt["net_amount"]) == 157500.0
    assert float(qt["gross_margin_pct"]) == 60.0
    assert qt["below_target_margin"] is False

    qt_sub = (await client.post(f"/api/growth/quotations/{qt['id']}/submit-approval")).json()
    assert qt_sub["status"] == "pending_approval"

    # Editing discount invalidates approval and flags below-target margin!
    qt_mod = (
        await client.patch(
            f"/api/growth/quotations/{qt['id']}/pricing",
            json={"discount_pct": 25, "reason": "Simulated discount spike"},
        )
    ).json()
    assert qt_mod["status"] == "invalidated"
    assert qt_mod["decision_id"] is None
    assert qt_mod["below_target_margin"] is True

    # 5. Append-only immutability check on growth_approval_history.
    hist = (
        await client.get(f"/api/growth/approval-history?entity_type=quotation&entity_id={qt['id']}")
    ).json()
    assert {h["action"] for h in hist} >= {"created", "submitted", "invalidated"}
    with pytest.raises(RaiseError):
        await db.execute("DELETE FROM growth_approval_history WHERE id = $1", UUID(hist[0]["id"]))
    with pytest.raises(RaiseError):
        await db.execute(
            "UPDATE growth_approval_history SET note = 'tampered' WHERE id = $1", UUID(hist[0]["id"])
        )

    # 6. Cross-workspace email attribution blocked (403) + duplicate idempotency key + honest OAuth block.
    cross_acct = await client.post(
        "/api/growth/outreach",
        json={
            "email_account_id": personal_acct["id"],
            "channel": "email",
            "subject": "Should fail isolation",
            "body_text": "Must never send via personal mailbox.",
            "is_simulated": False,
        },
    )
    assert cross_acct.status_code == 403

    company_gmail = (
        await client.post(
            "/api/email/accounts",
            json={"provider": "gmail", "address": "hello@eldrion.example.com"},
        )
    ).json()
    yesterday = (date.today() - timedelta(days=1)).isoformat()
    draft = (
        await client.post(
            "/api/growth/outreach",
            json={
                "email_account_id": company_gmail["id"],
                "channel": "email",
                "subject": "Intro test (unconfigured gmail)",
                "body_text": "Draft prepared for founder review.",
                "follow_up_due_date": yesterday,
                "idempotency_key": "outreach-idem-001",
                "is_simulated": False,
            },
        )
    ).json()
    assert draft["sending_account_address"] == "hello@eldrion.example.com"
    dup_idem = await client.post(
        "/api/growth/outreach",
        json={
            "channel": "email",
            "subject": "Different subject same idem",
            "body_text": "Duplicate idempotency key check.",
            "idempotency_key": "outreach-idem-001",
        },
    )
    assert dup_idem.status_code == 409

    out_sub = (await client.post(f"/api/growth/outreach/{draft['id']}/submit-approval")).json()
    await client.post(
        f"/api/executives/decisions/{out_sub['decision_id']}/decide",
        json={"decision": "approved", "founder_rationale": "Testing honest OAuth gate."},
    )
    oauth_blocked = await client.post(f"/api/growth/outreach/{draft['id']}/send")
    assert oauth_blocked.status_code == 403
    assert oauth_blocked.json()["error"]["code"] == "email_oauth_blocked"

    # 7. Sales events: lost requires lost_reason; replies/meetings/lost separated from actuals!
    bad_lost = await client.post(
        "/api/growth/sales-events",
        json={"company_id": sim_co["id"], "event_kind": "lost", "summary": "Missing reason"},
    )
    assert bad_lost.status_code == 400
    await client.post(
        "/api/growth/sales-events",
        json={
            "company_id": sim_co["id"],
            "pipeline_item_id": sim_pipe["id"],
            "event_kind": "reply_received",
            "summary": "SIMULATED reply",
            "customer_response": "Let us revisit next quarter.",
            "is_simulated": True,
        },
    )
    await client.post(
        "/api/growth/sales-events",
        json={
            "company_id": sim_co["id"],
            "pipeline_item_id": sim_pipe["id"],
            "event_kind": "lost",
            "lost_reason": "timing",
            "summary": "SIMULATED deferred timing",
            "is_simulated": True,
        },
    )

    actual_metrics = (await client.get("/api/growth/conversion-metrics")).json()
    assert actual_metrics["won_contracts"] == 0
    assert actual_metrics["lost_contracts"] == 0
    assert actual_metrics["proposals"] == 0
    assert actual_metrics["booked_usd"] == 0.0
    assert actual_metrics["collected_usd"] == 0.0

    all_metrics = (await client.get("/api/growth/conversion-metrics?include_simulated=true")).json()
    assert all_metrics["proposals"] == 1  # v1 superseded excluded
    assert all_metrics["conversations"] == 1
    assert all_metrics["lost_contracts"] == 1
    assert all_metrics["lost_reasons"] == {"timing": 1}

    # 8. 10-question CEO/CRO Daily Revenue Briefing (actual only!).
    brief = (await client.get("/api/growth/daily-briefing")).json()
    qs = brief["questions"]
    expected_keys = {
        "q1_approach_today",
        "q2_strongest_evidence",
        "q3_best_commercial_potential",
        "q4_overdue_follow_ups",
        "q5_replied_prospects",
        "q6_proposals_needing_review",
        "q7_stalled_opportunities",
        "q8_margin_or_delivery_risks",
        "q9_payments_needing_attention",
        "q10_top_three_founder_actions",
    }
    assert set(qs.keys()) == expected_keys
    assert len(qs["q4_overdue_follow_ups"]) == 1
    assert len(qs["q10_top_three_founder_actions"]) == 3
    assert brief["actual_revenue"]["collected_usd"] == 0.0

    # 9. Migration 2500 is strictly idempotent.
    sql = MIGRATION_2500.read_text(encoding="utf-8")
    await db.execute(sql)
    await db.execute(sql)
