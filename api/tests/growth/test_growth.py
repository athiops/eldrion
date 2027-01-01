"""Real-Postgres tests for Eldrion Growth, Market Intelligence & Revenue Pipeline."""

from __future__ import annotations

from datetime import date, timedelta
from pathlib import Path
from uuid import UUID

from demarly import db

MIGRATION_1900 = Path(__file__).resolve().parents[3] / "db" / "migrations" / "1900_eldrion_growth.sql"


async def test_growth_bootstrap_pipeline_dedupe_revenue_and_founder_approval(client):
    ws = (await client.get("/api/workspaces")).json()
    personal_id = UUID(next(w["id"] for w in ws if w["kind"] == "personal"))
    company_id = UUID(next(w["id"] for w in ws if w["kind"] == "company"))

    # Personal workspace blocked from company Growth endpoints.
    await client.post(f"/api/workspaces/{personal_id}/activate")
    assert (await client.get("/api/growth/cro-dashboard")).status_code == 403

    await client.post(f"/api/workspaces/{company_id}/activate")
    # Bootstrap 8 Growth specialists idempotently (6 original + Revenue Strategy + Offer & Pricing).
    boot1 = (await client.post("/api/growth/bootstrap")).json()
    boot2 = (await client.post("/api/growth/bootstrap")).json()
    assert len(boot1) == 8
    assert {b["name"] for b in boot1} == {b["name"] for b in boot2}

    # Market & competitor with provenance separation.
    mkt = (
        await client.post(
            "/api/growth/markets",
            json={
                "name": "India AI Operations",
                "industry": "Enterprise Software",
                "geography": "india",
                "addressable_market_usd": 5000000,
                "methodology": "Bottom-up target accounts x annual contract estimate",
                "data_provenance": "ai_estimate",
            },
        )
    ).json()
    assert mkt["data_provenance"] == "ai_estimate"

    comp = (
        await client.post(
            "/api/growth/competitors",
            json={
                "name": "Competitor Example",
                "website": "https://example.com",
                "positioning": "Workflow automation",
                "market_gaps": "No isolated multi-workspace governance",
                "source_url": "https://example.com/pricing",
                "data_provenance": "verified",
            },
        )
    ).json()
    assert comp["data_provenance"] == "verified"

    # Company domain deduplication.
    co = await client.post(
        "/api/growth/companies",
        json={
            "name": "Acme India Pvt Ltd",
            "website": "https://www.acme-example.in",
            "industry": "SaaS",
            "country": "India",
            "source_url": "https://acme-example.in/about",
        },
    )
    assert co.status_code == 201
    dup = await client.post(
        "/api/growth/companies",
        json={"name": "Acme Dup", "website": "https://acme-example.in/contact"},
    )
    assert dup.status_code == 409

    # Contact email deduplication + stale detection.
    ct = await client.post(
        "/api/growth/contacts",
        json={
            "company_id": co.json()["id"],
            "full_name": "Priya Nair",
            "role_title": "VP Engineering",
            "email": "priya@acme-example.in",
            "is_decision_maker": True,
            "source_url": "https://acme-example.in/team",
            "verification_status": "verified",
        },
    )
    assert ct.status_code == 201
    dup_ct = await client.post(
        "/api/growth/contacts",
        json={
            "company_id": co.json()["id"],
            "full_name": "Priya Duplicate",
            "email": "PRIYA@acme-example.in",
        },
    )
    assert dup_ct.status_code == 409

    # Offer gross margin math.
    offer = (
        await client.post(
            "/api/growth/offers",
            json={
                "name": "Eldrion Pilot",
                "billing_model": "milestone",
                "price_usd": 10000,
                "estimated_cost_usd": 2500,
            },
        )
    ).json()
    assert offer["gross_margin_usd"] == 7500.0
    assert offer["gross_margin_pct"] == 75.0

    # Pipeline blocks qualified_lead without evidence.
    bad_pipe = await client.post(
        "/api/growth/pipeline",
        json={"title": "Unverified lead", "stage": "qualified_lead"},
    )
    assert bad_pipe.status_code == 400

    pipe = (
        await client.post(
            "/api/growth/pipeline",
            json={
                "title": "Acme Pilot Deal",
                "stage": "qualified_lead",
                "market_id": mkt["id"],
                "company_id": co.json()["id"],
                "contact_id": ct.json()["id"],
                "offer_id": offer["id"],
                "fit_score": 22,
                "demand_score": 20,
                "budget_score": 18,
                "signal_score": 15,
                "evidence_summary": "Public hiring posts and inbound RFP note",
                "source_url": "https://acme-example.in/careers",
                "estimated_value_usd": 10000,
                "estimated_cost_usd": 2500,
                "recommended_next_action": "Submit scoped pilot proposal",
            },
        )
    ).json()
    assert pipe["total_score"] == 75

    # Outreach duplicate detection & mandatory founder approval lock.
    draft = (
        await client.post(
            "/api/growth/outreach",
            json={
                "pipeline_item_id": pipe["id"],
                "contact_id": ct.json()["id"],
                "channel": "email",
                "subject": "Pilot proposal for Acme",
                "body_text": "Sharing a brief pilot outline grounded in your public roadmap.",
            },
        )
    ).json()
    dup_draft = await client.post(
        "/api/growth/outreach",
        json={
            "contact_id": ct.json()["id"],
            "subject": "  pilot   proposal for acme ",
            "body_text": "Duplicate message",
        },
    )
    assert dup_draft.status_code == 409

    # Sending before founder approval MUST be denied!
    blocked_send = await client.post(f"/api/growth/outreach/{draft['id']}/send")
    assert blocked_send.status_code == 403

    # Submit for approval -> creates locked external_comms decision.
    pending = (await client.post(f"/api/growth/outreach/{draft['id']}/submit-approval")).json()
    assert pending["status"] == "pending_approval"
    assert pending["decision_id"] is not None

    # Still blocked until founder approves!
    still_blocked = await client.post(f"/api/growth/outreach/{draft['id']}/send")
    assert still_blocked.status_code == 403

    await client.post(
        f"/api/executives/decisions/{pending['decision_id']}/decide",
        json={"decision": "approved", "founder_rationale": "Verified public contact & scope."},
    )
    sent = await client.post(f"/api/growth/outreach/{draft['id']}/send")
    assert sent.status_code == 200
    assert sent.json()["status"] == "sent"

    # Revenue ledger strictly separates booked, invoiced, collected & enforces evidence on collected.
    bad_col = await client.post(
        "/api/growth/revenue",
        json={"entry_kind": "collected", "description": "Unverified payment", "amount_usd": 1000},
    )
    assert bad_col.status_code == 400

    yesterday = (date.today() - timedelta(days=1)).isoformat()
    await client.post(
        "/api/growth/revenue",
        json={
            "entry_kind": "booked",
            "pipeline_item_id": pipe["id"],
            "company_id": co.json()["id"],
            "description": "Pilot contract signed",
            "amount_usd": 10000,
            "cost_usd": 2500,
            "status": "open",
        },
    )
    await client.post(
        "/api/growth/revenue",
        json={
            "entry_kind": "invoiced",
            "company_id": co.json()["id"],
            "description": "Invoice #101",
            "amount_usd": 5000,
            "status": "open",
            "due_date": yesterday,
        },
    )
    await client.post(
        "/api/growth/revenue",
        json={
            "entry_kind": "collected",
            "company_id": co.json()["id"],
            "description": "Bank wire received",
            "amount_usd": 5000,
            "status": "paid",
            "evidence_ref": "bank:tx-2027-001",
        },
    )

    rev = (await client.get("/api/growth/revenue/summary")).json()
    assert rev["booked_usd"] == 10000.0
    assert rev["invoiced_usd"] == 5000.0
    assert rev["collected_usd"] == 5000.0
    assert rev["receivables_usd"] == 5000.0
    assert rev["overdue_invoices"] == 1
    assert rev["gross_margin_usd"] == 7500.0
    assert rev["gross_margin_pct"] == 75.0

    # Separate CMO and CRO dashboards.
    cmo = (await client.get("/api/growth/cmo-dashboard")).json()
    assert cmo["markets_total"] == 1
    assert cmo["estimated_markets"] == 1
    assert cmo["competitors_total"] == 1

    cro = (await client.get("/api/growth/cro-dashboard")).json()
    assert cro["pipeline_total"] == 1
    assert cro["pipeline_value_usd"] == 10000.0
    assert len(cro["top_revenue_actions"]) == 1

    # Migration 1900 is idempotent.
    sql = MIGRATION_1900.read_text(encoding="utf-8")
    await db.execute(sql)
    await db.execute(sql)
