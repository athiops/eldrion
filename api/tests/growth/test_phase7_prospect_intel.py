"""Real-Postgres acceptance tests for Phase 7 Checkpoint 2 — Prospect Intelligence & Orchestration.

Verifies:
1. Migration 2400 idempotency & DB CHECK (verified_fact requires source_url).
2. Personal workspace isolation (403 on all prospect intelligence endpoints).
3. 30 unique researched companies; Hiver & FunnelKit preserved with zero duplication.
4. Reproducible 10-factor scoring (sum=100), conservative unknown handling, stale evidence blocks priority_a.
5. Filtering & sorting on GET /api/growth/prospects.
6. Honest `provider_blocked` status when live LLM credentials are unset (zero fabricated research).
7. End-to-end 10-step agent orchestration (`mocked_test`) on Hiver & Rocketlane with structured claims,
   insufficient_evidence, conflict flagging, failure & retry via existing `exec_ops.retry_coordination_step()`.
8. Audit events & strict actual-vs-simulated separation.
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from pathlib import Path
from uuid import UUID

import pytest
from asyncpg import CheckViolationError

from demarly import db
from demarly.features.executives import llm_executor
from demarly.features.growth.scoring import FACTOR_WEIGHTS, score_prospect

MIGRATION_2400 = (
    Path(__file__).resolve().parents[3] / "db" / "migrations" / "2400_eldrion_phase7_prospect_intel.sql"
)


def test_scoring_weights_and_conservative_unknowns_and_stale_block():
    assert sum(FACTOR_WEIGHTS.values()) == 100
    now = datetime.now(UTC)

    # Unknown company: zero fabricated points, missing_info populated.
    empty_res = score_prospect({"name": "Unknown Co"}, now=now)
    assert empty_res["total_score"] < 35
    assert empty_res["qualification_status"] == "disqualified"
    assert len(empty_res["missing_info"]) >= 4

    # Strong evidence BUT stale (>100 days old) -> CANNOT be priority_a!
    stale_res = score_prospect(
        {
            "name": "Stale Co",
            "industry": "B2B SaaS / AI",
            "geography_bucket": "bengaluru",
            "icp_fit_notes": "Series A AI SaaS",
            "evidence_summary": "Hiring AI agent engineers and launching workflow automation APIs",
            "growth_signals": "Active hiring careers page AI launch",
            "source_url": "https://example.com/careers",
            "official_contact_channel": "mailto:jobs@example.com",
            "verified_public_contact": "jobs@example.com",
            "contact_verification_status": "verified",
            "recommended_offer_key": "ai-workflow-engineering",
            "confidence": "high",
            "last_verified_at": now - timedelta(days=120),
            "evidence_expiry_days": 90,
        },
        offer_margin_pct=64.0,
        now=now,
    )
    assert stale_res["evidence_freshness_status"] == "stale"
    assert stale_res["qualification_status"] != "priority_a"

    # Fresh identical input -> reproducible score & qualifies as priority_a.
    fresh_res1 = score_prospect(
        {
            "name": "Fresh Co",
            "industry": "B2B SaaS / AI",
            "geography_bucket": "bengaluru",
            "icp_fit_notes": "Series A AI SaaS",
            "evidence_summary": "Hiring AI agent engineers and launching workflow automation APIs",
            "growth_signals": "Active hiring careers page AI launch",
            "source_url": "https://example.com/careers",
            "official_contact_channel": "mailto:jobs@example.com",
            "verified_public_contact": "jobs@example.com",
            "contact_verification_status": "verified",
            "recommended_offer_key": "ai-workflow-engineering",
            "confidence": "high",
            "last_verified_at": now - timedelta(days=2),
            "evidence_expiry_days": 90,
        },
        offer_margin_pct=64.0,
        now=now,
    )
    fresh_res2 = score_prospect(
        {
            "name": "Fresh Co",
            "industry": "B2B SaaS / AI",
            "geography_bucket": "bengaluru",
            "icp_fit_notes": "Series A AI SaaS",
            "evidence_summary": "Hiring AI agent engineers and launching workflow automation APIs",
            "growth_signals": "Active hiring careers page AI launch",
            "source_url": "https://example.com/careers",
            "official_contact_channel": "mailto:jobs@example.com",
            "verified_public_contact": "jobs@example.com",
            "contact_verification_status": "verified",
            "recommended_offer_key": "ai-workflow-engineering",
            "confidence": "high",
            "last_verified_at": now - timedelta(days=2),
            "evidence_expiry_days": 90,
        },
        offer_margin_pct=64.0,
        now=now,
    )
    assert fresh_res1 == fresh_res2
    assert fresh_res1["qualification_status"] == "priority_a"
    # Conservative: commercial_potential without verified budget capped at 4/8!
    comm = next(f for f in fresh_res1["factors"] if f["factor"] == "commercial_potential")
    assert comm["score"] == 4


async def test_phase7_30_prospects_preservation_orchestration_and_isolation(client):
    ws = (await client.get("/api/workspaces")).json()
    personal_id = UUID(next(w["id"] for w in ws if w["kind"] == "personal"))
    company_id = UUID(next(w["id"] for w in ws if w["kind"] == "company"))

    # 1. Personal workspace isolation: 403 on all prospect intelligence routes.
    await client.post(f"/api/workspaces/{personal_id}/activate")
    assert (await client.post("/api/growth/prospects/seed-phase7")).status_code == 403
    assert (await client.get("/api/growth/prospects")).status_code == 403

    await client.post(f"/api/workspaces/{company_id}/activate")

    # 2. Pre-create Hiver & FunnelKit to prove strict preservation without duplication!
    pre_hiver = (
        await client.post(
            "/api/growth/companies",
            json={
                "name": "Hiver",
                "website": "https://hiverhq.com",
                "industry": "B2B SaaS / AI Customer Service",
                "country": "India",
                "icp_fit_notes": "Pre-existing Phase 6 Hiver record preserved.",
                "source_url": "https://hiverhq.com/careers",
                "confidence": "high",
            },
        )
    ).json()
    pre_hiver_pipe = (
        await client.post(
            "/api/growth/pipeline",
            json={
                "title": "Hiver Phase 6 Preserved Deal",
                "stage": "proposal",
                "company_id": pre_hiver["id"],
                "evidence_summary": "Pre-existing Phase 6 proposal history.",
                "source_url": "https://hiverhq.com/careers",
                "estimated_value_usd": 6000,
                "is_simulated": False,
            },
        )
    ).json()
    pre_fk = (
        await client.post(
            "/api/growth/companies",
            json={
                "name": "FunnelKit",
                "website": "https://www.funnelkit.com",
                "industry": "B2B SaaS / Marketing Automation",
                "country": "India",
                "icp_fit_notes": "Pre-existing Phase 6 FunnelKit record preserved.",
                "source_url": "https://www.funnelkit.com",
                "confidence": "high",
            },
        )
    ).json()

    # 3. Seed 30 real prospects twice (must be idempotent and preserve Hiver/FunnelKit!).
    seed1 = (await client.post("/api/growth/prospects/seed-phase7")).json()
    assert seed1["total_catalog"] == 30
    assert seed1["created"] == 28
    assert seed1["preserved"] == 2

    seed2 = (await client.post("/api/growth/prospects/seed-phase7")).json()
    assert seed2["created"] == 0
    assert seed2["preserved"] == 30

    # Verify Hiver commercial record & stage were preserved verbatim!
    hiver_stage = await db.fetchval(
        "SELECT stage FROM growth_pipeline_items WHERE id = $1", UUID(pre_hiver_pipe["id"])
    )
    assert hiver_stage == "proposal"
    hiver_notes = await db.fetchval(
        "SELECT icp_fit_notes FROM growth_companies WHERE id = $1", UUID(pre_hiver["id"])
    )
    assert hiver_notes == "Pre-existing Phase 6 Hiver record preserved."

    # 4. Verify 30 unique prospects, geography breakdown, source URLs & zero duplicates.
    all_res = (await client.get("/api/growth/prospects")).json()
    assert all_res["total"] == 30
    assert all_res["counts_by_geography"] == {
        "bengaluru": 9,
        "chennai": 8,
        "hosur": 3,
        "rest_of_india": 6,
        "international": 4,
    }
    domains = {i["normalized_domain"] for i in all_res["items"]}
    assert len(domains) == 30
    assert "hiverhq.com" in domains
    assert "funnelkit.com" in domains
    assert all(i["source_url"].startswith("https://") for i in all_res["items"])
    assert all(i["evidence_summary"] for i in all_res["items"])
    assert all(i["is_simulated"] is False for i in all_res["items"])

    # Filtering & sorting work cleanly.
    hosur = (await client.get("/api/growth/prospects?geography=hosur")).json()
    assert hosur["total"] == 3
    pri_a = (await client.get("/api/growth/prospects?qualification=priority_a")).json()
    assert pri_a["total"] >= 3

    # 5. DB CHECK forbids verified_fact with empty source_url.
    with pytest.raises(CheckViolationError):
        await db.execute(
            """
            INSERT INTO growth_prospect_claims (tenant_id, company_id, agent_name, claim_type, statement, source_url)
            VALUES ($1, $2, 'Test Agent', 'verified_fact', 'Unbacked fact', '')
            """,
            company_id,
            UUID(pre_fk["id"]),
        )

    # 6. Evidence refresh updates score & logs qualification history.
    refreshed = (
        await client.patch(
            f"/api/growth/prospects/{pre_fk['id']}/evidence",
            json={"reason": "Verified MCP integration docs update"},
        )
    ).json()
    assert refreshed["scoring"]["total_score"] >= 55

    # 7. Honest `provider_blocked` orchestration when live LLM credentials are unset.
    llm_executor.set_runner_override(None)
    blocked = (await client.post(f"/api/growth/prospects/{pre_hiver['id']}/research")).json()
    assert blocked["research_runs"][0]["execution_mode"] == "provider_blocked"
    assert blocked["research_runs"][0]["status"] == "blocked_provider"
    assert len(blocked["latest_steps"]) == 10

    # 8. End-to-end 10-step mocked orchestration on Hiver AND Rocketlane (clearly marked mocked_test!).
    rocketlane = next(i for i in all_res["items"] if i["normalized_domain"] == "rocketlane.com")

    async def fake_runner(body, base_url, model, api_key, timeout_s):
        sys_msg = body["messages"][0]["content"]
        if "Lead Generation" in sys_msg:
            content = (
                '{"position":"insufficient_evidence: no direct named decision-maker email public",'
                '"rationale":"Only official portal/careers email recorded.",'
                '"evidence_refs":["https://hiverhq.com/careers"],'
                '"assumptions":["Direct engineering lead email unverified"],'
                '"confidence":"low"}'
            )
        elif "AI CMO" in sys_msg:
            content = (
                '{"position":"Position strictly around reliability & governance, avoid unverified claims.",'
                '"rationale":"High credibility when grounded in public AI roadmap.",'
                '"evidence_refs":["https://hiverhq.com/careers"],'
                '"blocking_objections":["Verify claim wording avoids assuming internal bugs"],'
                '"confidence":"medium"}'
            )
        else:
            content = (
                '{"position":"Verified public AI agent initiative; recommend founder review.",'
                '"rationale":"Matches fixed-scope Eldrion sprint.",'
                '"evidence_refs":["https://hiverhq.com/careers"],'
                '"assumptions":["Budget unconfirmed"],'
                '"confidence":"high"}'
            )
        return {
            "choices": [{"message": {"content": content}}],
            "usage": {"prompt_tokens": 50, "completion_tokens": 30},
            "model": model,
        }

    llm_executor.set_runner_override(fake_runner)
    try:
        hiver_run = (await client.post(f"/api/growth/prospects/{pre_hiver['id']}/research")).json()
        assert hiver_run["research_runs"][0]["execution_mode"] == "mocked_test"
        assert len(hiver_run["latest_steps"]) == 10
        assert any(c["claim_type"] == "insufficient_evidence" for c in hiver_run["claims"])
        assert any(c["review_status"] == "conflicting" for c in hiver_run["claims"])

        rl_run = (await client.post(f"/api/growth/prospects/{rocketlane['id']}/research")).json()
        assert rl_run["research_runs"][0]["execution_mode"] == "mocked_test"
        assert rl_run["research_runs"][0]["status"] == "completed"
        assert len(rl_run["latest_steps"]) == 10

        # 9. Verify failure & retry reuse existing exec_ops.retry_coordination_step().
        from demarly.features.growth import orchestration as growth_orch

        user_id = await db.fetchval("SELECT id FROM users LIMIT 1")
        fail_run = await growth_orch.run_prospect_research(
            company_id,
            user_id,
            UUID(rocketlane["id"]),
            fail_on_step_order="3",
        )
        failed_step = next(s for s in fail_run["latest_steps"] if s["status"] == "failed")
        retried = await client.post(f"/api/growth/prospects/research-steps/{failed_step['id']}/retry")
        assert retried.status_code == 200
        assert retried.json()["retried_from_step_id"] == str(failed_step["id"])
        assert retried.json()["status"] == "queued"
    finally:
        llm_executor.set_runner_override(None)

    # 10. Verify audit trail recorded properly.
    actions = {
        r["action"]
        for r in await db.fetch(
            "SELECT action FROM activity_log WHERE tenant_id = $1 AND action LIKE 'growth.%'",
            company_id,
        )
    }
    assert {
        "growth.prospects.seeded_phase7",
        "growth.prospect.scored",
        "growth.prospect.refreshed",
        "growth.research.blocked_provider",
        "growth.research.completed",
    } <= actions

    # 11. Migration 2400 is strictly idempotent.
    sql = MIGRATION_2400.read_text(encoding="utf-8")
    await db.execute(sql)
    await db.execute(sql)
