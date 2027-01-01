"""10-step Prospect Research Agent Orchestration (reusing Eldrion executives & handoffs).

Zero duplicate runtimes: creates real `exec_coordination_runs` + `exec_coordination_steps`,
assigns existing `GROWTH_SPECIALISTS` & executives (CRO, CMO, CEO), persists structured
provenance claims in `growth_prospect_claims`, and enforces honest `provider_blocked` status
whenever live LLM credentials are unconfigured (never fakes autonomous AI research).
"""

from __future__ import annotations

import json
from typing import Any
from uuid import UUID

from demarly import db
from demarly.activity import log_activity
from demarly.errors import Conflict, NotFound
from demarly.features.executives import llm_executor
from demarly.features.executives import operations as exec_ops
from demarly.features.executives import service as exec_service
from demarly.features.orchestrator import settings as orch_settings
from demarly.ids import new_public_id

from . import service as growth_service

# Canonical 10-step coordinated prospect research workflow (exact order specified in Checkpoint 2).
RESEARCH_WORKFLOW_STEPS: tuple[dict[str, str], ...] = (
    {
        "order": "1",
        "actor_kind": "agent",
        "agent_name": "Market Research Agent",
        "from_role": "cmo",
        "to_role": "cmo",
        "goal": "Verify company profile, geography, industry context, and public source URLs.",
    },
    {
        "order": "2",
        "actor_kind": "agent",
        "agent_name": "Customer Intelligence Agent",
        "from_role": "cro",
        "to_role": "cro",
        "goal": "Evaluate ICP fit, public evidence of business need, and separate facts from hypotheses.",
    },
    {
        "order": "3",
        "actor_kind": "agent",
        "agent_name": "Competitor Intelligence Agent",
        "from_role": "cmo",
        "to_role": "cmo",
        "goal": "Identify competing service/software alternatives and realistic differentiation gaps.",
    },
    {
        "order": "4",
        "actor_kind": "agent",
        "agent_name": "Lead Generation Agent",
        "from_role": "cro",
        "to_role": "cro",
        "goal": "Verify public business contact channels ONLY (return insufficient_evidence if unverified).",
    },
    {
        "order": "5",
        "actor_kind": "agent",
        "agent_name": "Business Development Agent",
        "from_role": "cro",
        "to_role": "cro",
        "goal": "Evaluate qualification status (priority_a/b/c/disqualified) and missing information.",
    },
    {
        "order": "6",
        "actor_kind": "agent",
        "agent_name": "Revenue Strategy Agent",
        "from_role": "cro",
        "to_role": "cro",
        "goal": "Assess opportunity priority, speed to first INR 1,00,000, and sales effort.",
    },
    {
        "order": "7",
        "actor_kind": "agent",
        "agent_name": "Offer & Pricing Agent",
        "from_role": "cro",
        "to_role": "cro",
        "goal": "Recommend an existing Eldrion package and check cost/margin (no price commitment).",
    },
    {
        "order": "8",
        "actor_kind": "executive",
        "agent_name": "AI CRO",
        "from_role": "ceo",
        "to_role": "cro",
        "goal": "Review commercial relevance, realistic win probability, and contact strategy.",
    },
    {
        "order": "9",
        "actor_kind": "executive",
        "agent_name": "AI CMO",
        "from_role": "ceo",
        "to_role": "cmo",
        "goal": "Review market positioning, truthfulness of claims, and differentiation.",
    },
    {
        "order": "10",
        "actor_kind": "executive",
        "agent_name": "AI CEO",
        "from_role": "ceo",
        "to_role": "ceo",
        "goal": "Prepare concise founder recommendation with risks, missing info, and next action.",
    },
)


def _classify_claim_type(raw: str | None, source_url: str) -> str:
    val = (raw or "").strip().lower()
    if val == "verified_fact" and not source_url.strip():
        return "insufficient_evidence"
    if val in ("verified_fact", "inference", "unknown", "insufficient_evidence"):
        return val
    return "inference" if source_url else "insufficient_evidence"


async def run_prospect_research(
    tenant_id: UUID,
    user_id: UUID,
    company_id: UUID,
    *,
    fail_on_step_order: str | None = None,
) -> dict[str, Any]:
    """Run the 10-step coordinated research workflow for one prospect company.

    - Reuses `exec_coordination_runs` + `exec_coordination_steps` + `growth_prospect_claims`.
    - When no live LLM provider is configured AND no test runner override is active, creates
      the real plan rows, sets `execution_mode = 'provider_blocked'`, and returns honestly
      without fabricating agent findings!
    - Never sends emails, creates proposals, commits prices, or makes financial commitments.
    """
    await exec_service.ensure_executive_office(tenant_id, user_id)
    specialists = await growth_service.bootstrap_growth_workforce(tenant_id, user_id)
    agent_by_name = {s["name"]: UUID(s["agent_id"]) for s in specialists}

    company = await db.fetchrow(
        "SELECT * FROM growth_companies WHERE tenant_id = $1 AND id = $2", tenant_id, company_id
    )
    if company is None:
        raise NotFound("Prospect company not found in this workspace.")

    pipe_row = await db.fetchrow(
        """
        SELECT id FROM growth_pipeline_items
        WHERE tenant_id = $1 AND company_id = $2
        ORDER BY created_at DESC LIMIT 1
        """,
        tenant_id,
        company_id,
    )
    exec_rows = await db.fetch(
        "SELECT id, role_key, display_name FROM exec_executives WHERE tenant_id = $1", tenant_id
    )
    exec_by_role = {r["role_key"]: dict(r) for r in exec_rows}
    ceo_id = exec_by_role["ceo"]["id"]

    # Determine real execution mode honestly (NEVER pretend mocked tests are live LLM!).
    has_runner_override = llm_executor._RUNNER_OVERRIDE is not None
    if has_runner_override:
        execution_mode = "mocked_test"
        provider_ready = True
    else:
        config, _source = await orch_settings.load(tenant_id)
        provider_ready = bool(config.base_url and config.model)
        execution_mode = "live_llm" if provider_ready else "provider_blocked"

    correlation_id = new_public_id("cor")
    run_row = await db.fetchrow(
        """
        INSERT INTO exec_coordination_runs (
            tenant_id, public_id, objective, initiator_executive_id,
            status, max_depth, max_steps, correlation_id, created_by
        )
        VALUES ($1, $2, $3, $4, $5, 3, 15, $6, $7)
        RETURNING *
        """,
        tenant_id,
        new_public_id("run"),
        f"Prospect intelligence research: {company['name']} ({company['website']})",
        ceo_id,
        "running" if provider_ready else "awaiting_founder",
        correlation_id,
        user_id,
    )
    run_id = run_row["id"]

    step_ids: dict[str, UUID] = {}
    for spec in RESEARCH_WORKFLOW_STEPS:
        from_exec = exec_by_role[spec["from_role"]]["id"]
        to_exec = exec_by_role[spec["to_role"]]["id"] if spec["actor_kind"] == "executive" else None
        to_agent = agent_by_name.get(spec["agent_name"]) if spec["actor_kind"] == "agent" else None
        step_row = await db.fetchrow(
            """
            INSERT INTO exec_coordination_steps (
                tenant_id, run_id, from_executive_id, to_executive_id, to_agent_id,
                depth, delegation_path, instruction, status
            )
            VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9)
            RETURNING id
            """,
            tenant_id,
            run_id,
            from_exec,
            to_exec,
            to_agent,
            1 if spec["actor_kind"] == "agent" else 0,
            [from_exec],
            f"[{spec['order']}/10 {spec['agent_name']}] {company['name']}: {spec['goal']}",
            "queued",
        )
        step_ids[spec["order"]] = step_row["id"]

    await db.execute(
        "UPDATE exec_coordination_runs SET step_count = $3 WHERE tenant_id = $1 AND id = $2",
        tenant_id,
        run_id,
        len(RESEARCH_WORKFLOW_STEPS),
    )

    research_run = await db.fetchrow(
        """
        INSERT INTO growth_prospect_research_runs (
            tenant_id, company_id, pipeline_item_id, coordination_run_id,
            execution_mode, status, created_by
        )
        VALUES ($1, $2, $3, $4, $5, $6, $7)
        RETURNING *
        """,
        tenant_id,
        company_id,
        pipe_row["id"] if pipe_row else None,
        run_id,
        execution_mode,
        "running" if provider_ready else "blocked_provider",
        user_id,
    )

    if not provider_ready:
        blocker_msg = (
            "Live LLM provider unconfigured (ROUTER_MODEL_BASE_URL / ROUTER_MODEL unset). "
            "Autonomous 10-step research is BLOCKED — zero findings fabricated."
        )
        await db.execute(
            """
            UPDATE growth_prospect_research_runs
            SET status = 'blocked_provider', error_message = $3
            WHERE tenant_id = $1 AND id = $2
            """,
            tenant_id,
            research_run["id"],
            blocker_msg,
        )
        await db.execute(
            "UPDATE growth_companies SET research_status = 'blocked_provider' WHERE tenant_id = $1 AND id = $2",
            tenant_id,
            company_id,
        )
        await db.execute(
            "UPDATE exec_coordination_runs SET ceo_consolidation = $3 WHERE tenant_id = $1 AND id = $2",
            tenant_id,
            run_id,
            blocker_msg,
        )
        await log_activity(
            tenant_id,
            actor_type="user",
            actor_id=user_id,
            action="growth.research.blocked_provider",
            entity_type="growth_company",
            entity_id=company_id,
            details={"run_id": str(run_id), "execution_mode": execution_mode},
        )
        return await get_company_research_state(tenant_id, company_id)

    # Execute each step through existing llm_executor (live LLM or explicit test runner override).
    claims_saved = 0
    conflicts: list[str] = []
    missing_all: list[str] = []
    prior_contributions: list[dict[str, Any]] = []
    ceo_rec = ""
    had_failure = False
    insufficient_seen = False

    company_context_text = json.dumps(
        {
            "company_name": company["name"],
            "website": company["website"],
            "location": company["location"],
            "industry": company["industry"],
            "evidence_summary": company["evidence_summary"],
            "source_url": company["source_url"],
            "verified_public_contact": company["verified_public_contact"],
            "official_contact_channel": company["official_contact_channel"],
            "recommended_offer_key": company["recommended_offer_key"],
        },
        ensure_ascii=False,
    )

    for spec in RESEARCH_WORKFLOW_STEPS:
        step_id = step_ids[spec["order"]]
        if fail_on_step_order and spec["order"] == fail_on_step_order:
            await db.execute(
                """
                UPDATE exec_coordination_steps
                SET status = 'failed', error = 'Simulated transient step failure for retry verification.'
                WHERE tenant_id = $1 AND id = $2
                """,
                tenant_id,
                step_id,
            )
            had_failure = True
            break

        exec_meta = exec_by_role[spec["to_role"]]
        llm_res = await llm_executor.execute_executive_call(
            tenant_id,
            executive={
                "role_key": spec["to_role"],
                "display_name": spec["agent_name"],
                "title": spec["agent_name"],
                "active_revision": {
                    "responsibilities": [spec["goal"]],
                    "domain_boundaries": [
                        "Never fabricate contacts, emails, budgets, or buying interest.",
                        "Never send emails, propose contracts, or commit prices autonomously.",
                        "Return insufficient_evidence if source evidence is missing.",
                    ],
                },
            },
            instruction=f"[{spec['order']}/10 {spec['agent_name']}] {spec['goal']}",
            objective=f"Prospect intelligence research for {company['name']}",
            context_text=company_context_text,
            prior_contributions=prior_contributions,
        )
        if llm_res.outcome != "ok" or llm_res.output is None:
            await db.execute(
                "UPDATE exec_coordination_steps SET status = 'failed', error = $3 WHERE tenant_id = $1 AND id = $2",
                tenant_id,
                step_id,
                llm_res.error or llm_res.outcome,
            )
            had_failure = True
            continue

        out = llm_res.output
        src = (out.evidence_refs[0] if out.evidence_refs else company["source_url"] or "").strip()
        if src and not src.startswith(("http://", "https://", "mailto:")):
            src = company["source_url"] or ""
        claim_type = _classify_claim_type(
            "insufficient_evidence" if "insufficient_evidence" in out.position.lower() else (
                "verified_fact" if src and out.confidence == "high" else "inference"
            ),
            src,
        )
        if claim_type == "insufficient_evidence":
            insufficient_seen = True
        review_status = "conflicting" if out.blocking_objections else "pending_review"
        if out.blocking_objections:
            conflicts.extend(out.blocking_objections)
        missing_all.extend(out.assumptions)

        await db.execute(
            """
            INSERT INTO growth_prospect_claims (
                tenant_id, company_id, coordination_run_id, coordination_step_id,
                agent_name, role_key, claim_type, statement, source_url,
                confidence, review_status
            )
            VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10, $11)
            """,
            tenant_id,
            company_id,
            run_id,
            step_id,
            spec["agent_name"],
            exec_meta["role_key"],
            claim_type,
            (out.position or out.rationale or "insufficient_evidence")[:2000],
            src,
            out.confidence or "low",
            review_status,
        )
        claims_saved += 1

        step_status = "conflict" if out.blocking_objections else "verified"
        await db.execute(
            """
            UPDATE exec_coordination_steps
            SET status = $3, position = $4, rationale = $5, evidence_refs = $6,
                assumptions = $7, risks = $8, blocking_objections = $9,
                confidence = $10, result_summary = $11, verified_at = now()
            WHERE tenant_id = $1 AND id = $2
            """,
            tenant_id,
            step_id,
            step_status,
            out.position[:1000],
            out.rationale[:2000],
            out.evidence_refs[:20],
            out.assumptions[:20],
            out.risks[:20],
            out.blocking_objections[:10],
            out.confidence or "low",
            (out.position or out.rationale)[:1000],
        )
        if spec["order"] == "10":
            ceo_rec = (out.position or out.rationale)[:2000]
        prior_contributions.append(
            {
                "role_key": spec["agent_name"],
                "position": out.position[:400],
                "risks": out.risks[:5],
                "blocking_objections": out.blocking_objections[:5],
            }
        )

    final_status = (
        "failed" if had_failure
        else "insufficient_evidence" if insufficient_seen and claims_saved == 0
        else "completed"
    )
    run_status = "failed" if had_failure else "conflict_detected" if conflicts else "completed"
    await db.execute(
        """
        UPDATE exec_coordination_runs
        SET status = $3, ceo_consolidation = $4, conflict_summary = $5
        WHERE tenant_id = $1 AND id = $2
        """,
        tenant_id,
        run_id,
        run_status,
        ceo_rec,
        "; ".join(conflicts)[:1000],
    )
    await db.execute(
        """
        UPDATE growth_prospect_research_runs
        SET status = $3, ceo_recommendation = $4, conflict_notes = $5, missing_info = $6
        WHERE tenant_id = $1 AND id = $2
        """,
        tenant_id,
        research_run["id"],
        final_status,
        ceo_rec,
        "; ".join(conflicts)[:1000],
        list(dict.fromkeys(m[:200] for m in missing_all))[:20],
    )
    await db.execute(
        "UPDATE growth_companies SET research_status = $3 WHERE tenant_id = $1 AND id = $2",
        tenant_id,
        company_id,
        final_status,
    )
    await log_activity(
        tenant_id,
        actor_type="user",
        actor_id=user_id,
        action="growth.research.completed" if final_status == "completed" else "growth.research.partial_or_failed",
        entity_type="growth_company",
        entity_id=company_id,
        details={
            "run_id": str(run_id),
            "execution_mode": execution_mode,
            "claims_saved": claims_saved,
            "conflicts": len(conflicts),
        },
    )
    return await get_company_research_state(tenant_id, company_id)


async def retry_research_step(tenant_id: UUID, user_id: UUID, step_id: UUID) -> dict[str, Any]:
    """Reuse `exec_ops.retry_coordination_step()` directly — zero duplicate retry logic."""
    try:
        return await exec_ops.retry_coordination_step(tenant_id, user_id, step_id)
    except Conflict:
        raise


async def get_company_research_state(tenant_id: UUID, company_id: UUID) -> dict[str, Any]:
    await exec_service._require_company_tenant(tenant_id)
    company = await db.fetchrow(
        "SELECT * FROM growth_companies WHERE tenant_id = $1 AND id = $2", tenant_id, company_id
    )
    if company is None:
        raise NotFound("Prospect company not found.")
    runs = await db.fetch(
        """
        SELECT r.*, cr.public_id AS coordination_public_id, cr.status AS coordination_status
        FROM growth_prospect_research_runs r
        JOIN exec_coordination_runs cr ON cr.tenant_id = r.tenant_id AND cr.id = r.coordination_run_id
        WHERE r.tenant_id = $1 AND r.company_id = $2
        ORDER BY r.created_at DESC
        LIMIT 10
        """,
        tenant_id,
        company_id,
    )
    claims = await db.fetch(
        """
        SELECT * FROM growth_prospect_claims
        WHERE tenant_id = $1 AND company_id = $2
        ORDER BY created_at ASC
        LIMIT 100
        """,
        tenant_id,
        company_id,
    )
    steps: list[dict[str, Any]] = []
    if runs:
        latest_coord_id = runs[0]["coordination_run_id"]
        step_rows = await db.fetch(
            """
            SELECT s.*, e.role_key AS to_role, e.display_name AS to_exec_name, a.name AS to_agent_name
            FROM exec_coordination_steps s
            LEFT JOIN exec_executives e ON e.tenant_id = s.tenant_id AND e.id = s.to_executive_id
            LEFT JOIN agents a ON a.tenant_id = s.tenant_id AND a.id = s.to_agent_id
            WHERE s.tenant_id = $1 AND s.run_id = $2
            ORDER BY s.created_at ASC
            """,
            tenant_id,
            latest_coord_id,
        )
        steps = [dict(r) for r in step_rows]
    qual_hist = await db.fetch(
        """
        SELECT * FROM growth_qualification_history
        WHERE tenant_id = $1 AND company_id = $2
        ORDER BY created_at DESC
        LIMIT 20
        """,
        tenant_id,
        company_id,
    )
    return {
        "company": dict(company),
        "research_runs": [dict(r) for r in runs],
        "latest_steps": steps,
        "claims": [dict(c) for c in claims],
        "qualification_history": [dict(q) for q in qual_hist],
        "note": json.loads(json.dumps({"autonomy": "research_only_no_external_send"})),
    }
