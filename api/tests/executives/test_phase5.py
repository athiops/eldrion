"""Real-Postgres tests for Eldrion Phase 5 — Autonomous Business Operations.

Covers:
- 5A: Provider integration (OpenAI-compatible, Anthropic-compatible, HTTP 429 rate-limit handling,
      real cost accounting vs unavailable, unconfigured probe honesty, secret safety).
- 5B: Complete AI workforce ops (assign/revoke dept agents, task ownership, manual step-level
      handoff dispatch, step retry with retried_from_step_id, step cancel propagating to handoff,
      audit trail).
- 5C: CEO-led operational picture & daily/weekly reports (zero Personal leakage).
- 5D: Proactive intelligence sweep detecting delays, bottlenecks, unassigned work, dependency
      conflicts, repeated failures, resource constraints, emerging risks, opportunities, and
      priority changes with evidence, confidence, responsible executive, and deduplication.
- 5E: Graduated autonomy levels (0-4), security_policy DB locks, sensitive executive ceiling,
      server-side autonomy gate audit logging.
- 5F: Unified Command Center summary with strict Personal/HQ isolation.
- Migration 1800 idempotency.
"""

from __future__ import annotations

import json
from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path
from uuid import UUID, uuid4

import httpx
import pytest
from asyncpg import CheckViolationError

from demarly import db
from demarly.errors import Forbidden
from demarly.features.executives import autonomy, llm_executor
from demarly.features.orchestrator import settings as orch_settings
from demarly.features.orchestrator.schemas import SettingsUpdate

MIGRATION_1800 = Path(__file__).resolve().parents[3] / "db" / "migrations" / "1800_eldrion_phase5.sql"


@pytest.fixture(autouse=True)
def _reset_llm_overrides():
    llm_executor.set_runner_override(None)
    llm_executor.set_transport_override(None)
    yield
    llm_executor.set_runner_override(None)
    llm_executor.set_transport_override(None)


async def _company_tenant_id(client) -> UUID:
    ws = (await client.get("/api/workspaces")).json()
    return UUID(next(w["id"] for w in ws if w["kind"] == "company"))


async def _personal_tenant_id(client) -> UUID:
    ws = (await client.get("/api/workspaces")).json()
    return UUID(next(w["id"] for w in ws if w["kind"] == "personal"))


async def test_5a_provider_unconfigured_probe_and_real_http_transports(client):
    # Unconfigured provider probe must report unconfigured honestly (never fake ok).
    probe = await client.post("/api/executives/provider-test")
    assert probe.status_code == 200
    assert probe.json()["ok"] is False
    assert probe.json()["status"] == "unconfigured"

    company_id = await _company_tenant_id(client)
    # Save encrypted workspace credential via existing orchestrator settings store.
    await orch_settings.save(
        company_id,
        SettingsUpdate(
            mode="model",
            base_url="https://llm.example.test/v1",
            model="gpt-test-model",
            api_key="sk-test-secret-do-not-leak",
        ),
    )

    seen_auth: list[str | None] = []
    attempt_counter = {"n": 0}

    def openai_rate_limit_then_ok(req: httpx.Request) -> httpx.Response:
        seen_auth.append(req.headers.get("authorization"))
        attempt_counter["n"] += 1
        if attempt_counter["n"] == 1:
            return httpx.Response(429, headers={"Retry-After": "0.05"}, json={"error": "rate limited"})
        content = json.dumps(
            {
                "position": "Proceed with staged rollout",
                "rationale": "Verified unit tests green.",
                "key_findings": ["All gates green"],
                "evidence_refs": ["ci:run-1"],
                "assumptions": [],
                "risks": ["Capacity spike"],
                "blocking_objections": [],
                "recommended_actions": ["Stage beta"],
                "confidence": "high",
                "deliverable_markdown": "### Plan\nRoll out gradually.",
            }
        )
        return httpx.Response(
            200,
            json={
                "choices": [{"message": {"content": content}}],
                "usage": {"prompt_tokens": 120, "completion_tokens": 80, "cost": 0.0042},
            },
        )

    llm_executor.set_transport_override(httpx.MockTransport(openai_rate_limit_then_ok))

    execs = (await client.get("/api/executives")).json()
    cto = next(e for e in execs if e["role_key"] == "cto")
    res = await llm_executor.execute_executive_call(
        company_id, cto, "Plan rollout", objective="Launch Eldrion", max_retries=2
    )
    assert res.outcome == "ok"
    assert res.rate_limited_count == 1
    assert res.input_tokens == 120
    assert res.output_tokens == 80
    assert res.cost_usd == Decimal("0.0042")
    assert res.cost_source == "provider_usage"
    assert seen_auth[0] == "Bearer sk-test-secret-do-not-leak"

    # Provider status never exposes raw secret key.
    status = (await client.get("/api/executives/provider-status")).json()
    assert status["configured"] is True
    assert status["has_api_key"] is True
    assert "sk-test-secret-do-not-leak" not in json.dumps(status)

    # Anthropic-compatible translation & unavailable cost accounting (never fabricated).
    def anthropic_ok(req: httpx.Request) -> httpx.Response:
        assert req.url.path.endswith("/messages")
        assert req.headers.get("x-api-key") == "sk-test-secret-do-not-leak"
        assert req.headers.get("anthropic-version") == "2023-06-01"
        body = json.dumps(
            {
                "position": "Architecture sound",
                "rationale": "Uses Postgres composite keys.",
                "confidence": "medium",
            }
        )
        return httpx.Response(
            200,
            json={
                "content": [{"type": "text", "text": body}],
                "usage": {"input_tokens": 90, "output_tokens": 45},
            },
        )

    llm_executor.set_transport_override(httpx.MockTransport(anthropic_ok))
    cto_anth = {
        **cto,
        "active_revision": {**(cto["active_revision"] or {}), "provider_kind": "anthropic_compatible"},
    }
    res2 = await llm_executor.execute_executive_call(
        company_id, cto_anth, "Review architecture", objective="Launch Eldrion", max_retries=0
    )
    assert res2.outcome == "ok"
    assert res2.input_tokens == 90
    assert res2.output_tokens == 45
    assert res2.cost_usd is None
    assert res2.cost_source == "unavailable"

    # Exhausted HTTP 429 returns rate_limited honestly.
    llm_executor.set_transport_override(
        httpx.MockTransport(lambda _r: httpx.Response(429, headers={"Retry-After": "0.05"}))
    )
    res3 = await llm_executor.execute_executive_call(
        company_id, cto, "Check limits", objective="Launch Eldrion", max_retries=1
    )
    assert res3.outcome == "rate_limited"
    assert res3.http_status == 429
    assert res3.rate_limited_count == 2


async def test_5b_workforce_assign_revoke_dispatch_retry_cancel_and_audit(client):
    execs = (await client.get("/api/executives")).json()
    ceo = next(e for e in execs if e["role_key"] == "ceo")
    cto = next(e for e in execs if e["role_key"] == "cto")
    depts = (await client.get("/api/executives/departments")).json()
    exec_dept = next(d for d in depts if d["slug"] == "executive-office")

    # Create a real Demarly agent and assign to Executive Office with scope ceiling.
    agent = (
        await client.post(
            "/api/agents",
            json={"name": "Ops Worker", "title": "Specialist", "adapter_type": "mailbox"},
        )
    ).json()
    assigned = await client.post(
        f"/api/executives/departments/{exec_dept['id']}/agents",
        json={"agent_id": agent["id"], "role_label": "Executor", "allowed_scopes": ["research:read"]},
    )
    assert assigned.status_code == 201

    # Task ownership fields persist cleanly.
    task = (
        await client.post(
            "/api/work/tasks",
            json={
                "title": "Audit database backups",
                "owner_executive_id": cto["id"],
                "assigned_agent_id": agent["id"],
            },
        )
    ).json()
    assert task["owner_executive_id"] == cto["id"]
    assert task["assigned_agent_id"] == agent["id"]

    # Create coordination run + step targeting CTO (without dispatching handoff yet).
    run = (
        await client.post(
            "/api/executives/coordination",
            json={"objective": "Verify backup readiness", "initiator_role": "ceo"},
        )
    ).json()
    step = (
        await client.post(
            f"/api/executives/coordination/{run['id']}/steps",
            json={
                "from_executive_id": ceo["id"],
                "to_executive_id": cto["id"],
                "instruction": "Check backup automation",
            },
        )
    ).json()

    # Scope escalation blocked on manual dispatch.
    bad_disp = await client.post(
        f"/api/executives/coordination/steps/{step['id']}/dispatch-handoff",
        json={"agent_id": agent["id"], "delegated_scopes": ["admin:write"]},
    )
    assert bad_disp.status_code == 403

    # Authorized manual dispatch creates a real Demarly handoff.
    disp = await client.post(
        f"/api/executives/coordination/steps/{step['id']}/dispatch-handoff",
        json={"agent_id": agent["id"], "delegated_scopes": ["research:read"]},
    )
    assert disp.status_code == 200
    assert disp.json()["handoff_id"] is not None
    assert disp.json()["status"] == "delegated"

    # Live handoff state appears in coordination listing.
    runs = (await client.get("/api/executives/coordination")).json()
    loaded_step = next(r for r in runs if r["id"] == run["id"])["steps"][0]
    assert loaded_step["handoff_state"] is not None

    # Mark step failed, then retry -> linked via retried_from_step_id.
    fail_res = await client.post(
        f"/api/executives/coordination/steps/{step['id']}/result",
        json={"status": "failed", "error": "Temporary timeout"},
    )
    assert fail_res.status_code == 200
    retried = await client.post(f"/api/executives/coordination/steps/{step['id']}/retry")
    assert retried.status_code == 201
    assert retried.json()["retried_from_step_id"] == step["id"]

    # Cancel step propagates cleanly.
    cancelled = await client.post(f"/api/executives/coordination/steps/{step['id']}/cancel")
    assert cancelled.status_code == 200
    assert cancelled.json()["status"] == "cancelled"

    # Revoke agent assignment from department.
    rev = await client.delete(f"/api/executives/departments/{exec_dept['id']}/agents/{agent['id']}")
    assert rev.status_code == 204
    dept_agents = (await client.get(f"/api/executives/departments/{exec_dept['id']}/agents")).json()
    assert dept_agents == []

    # Audit trail records all actions.
    audit = (await client.get("/api/executives/audit")).json()
    actions = {a["action"] for a in audit}
    assert "dept.agent.assigned" in actions
    assert "dept.agent.revoked" in actions
    assert "exec.step.handoff_dispatched" in actions
    assert "exec.step.retried" in actions
    assert "exec.step.cancelled" in actions


async def test_5c_5d_5f_ceo_picture_reports_proactive_intelligence_and_command_isolation(client):
    company_id = await _company_tenant_id(client)
    personal_id = await _personal_tenant_id(client)
    yesterday = (date.today() - timedelta(days=2)).isoformat()
    next_week = (date.today() + timedelta(days=5)).isoformat()

    # Seed Personal secret data — must NEVER leak to CEO picture, reports, or company operations!
    await client.post(f"/api/workspaces/{personal_id}/activate")
    await client.post("/api/work/daily", json={"title": "PERSONAL_PRIVATE_DIARY_XYZ", "item_kind": "focus"})
    await client.post("/api/work/tasks", json={"title": "PERSONAL_SECRET_ERRAND_999", "due_date": next_week})

    # Switch back to Company workspace.
    await client.post(f"/api/workspaces/{company_id}/activate")
    execs = (await client.get("/api/executives")).json()
    ceo = next(e for e in execs if e["role_key"] == "ceo")
    depts = (await client.get("/api/executives/departments")).json()
    eng = next(d for d in depts if d["slug"] == "engineering")

    # Seed conditions for proactive intelligence detectors:
    # delayed critical project with milestone (0 completed), overdue + unassigned task,
    # dependency conflict, 2 blocked/overdue OKRs (department bottleneck), high-progress OKR (opportunity),
    # conflict_detected run (emerging risk), overloaded agent (3 open handoffs -> resource constraint).
    proj = (
        await client.post(
            "/api/work/projects",
            json={"title": "Eldrion v2 Launch", "priority": "critical", "target_date": yesterday},
        )
    ).json()
    await client.post(f"/api/work/projects/{proj['id']}/milestones", json={"title": "GA Release"})
    dep_task = (
        await client.post(
            "/api/work/tasks",
            json={"title": "Legacy migration", "status": "cancelled", "project_id": proj["id"]},
        )
    ).json()
    open_task = (
        await client.post(
            "/api/work/tasks",
            json={"title": "Ship release notes", "due_date": yesterday, "priority": "high", "project_id": proj["id"]},
        )
    ).json()
    await client.post(
        f"/api/work/tasks/{open_task['id']}/dependencies",
        json={"depends_on_task_id": dep_task["id"]},
    )
    o1 = (
        await client.post(
            "/api/executives/objectives",
            json={"department_id": eng["id"], "title": "Core API SLA", "due_date": yesterday},
        )
    ).json()
    await client.patch(f"/api/executives/objectives/{o1['id']}", json={"status": "blocked", "blockers": "Load issue"})
    await client.post(
        "/api/executives/objectives",
        json={"department_id": eng["id"], "title": "Zero-downtime deploy", "due_date": yesterday},
    )
    o_opp = (
        await client.post(
            "/api/executives/objectives",
            json={"department_id": eng["id"], "title": "Docs automation"},
        )
    ).json()
    await client.post(
        f"/api/executives/objectives/{o_opp['id']}/key-results",
        json={"title": "Docs covered", "baseline_value": 0, "current_value": 90, "target_value": 100},
    )
    run = (
        await client.post(
            "/api/executives/coordination",
            json={"objective": "Pricing debate", "initiator_role": "ceo"},
        )
    ).json()
    cfo = next(e for e in execs if e["role_key"] == "cfo")
    step = (
        await client.post(
            f"/api/executives/coordination/{run['id']}/steps",
            json={"from_executive_id": ceo["id"], "to_executive_id": cfo["id"], "instruction": "Review price"},
        )
    ).json()
    await client.post(
        f"/api/executives/coordination/steps/{step['id']}/result",
        json={"status": "conflict", "blocking_objections": ["Margin too thin"]},
    )
    # Overloaded agent (3 open handoffs)
    ag = (await client.post("/api/agents", json={"name": "Busy Bot", "adapter_type": "mailbox"})).json()
    for i in range(3):
        await db.execute(
            """
            INSERT INTO handoffs (tenant_id, public_id, agent_id, title, brief, state, created_by_type)
            VALUES ($1, $2, $3, $4, 'work', 'queued', 'orchestrator')
            """,
            company_id,
            f"ho_p5_{uuid4().hex[:8]}_{i}",
            UUID(ag["id"]),
            f"Load job {i}",
        )

    sweep1 = (await client.post("/api/executives/alerts/sweep")).json()
    assert sweep1["created"] >= 8
    sweep2 = (await client.post("/api/executives/alerts/sweep")).json()
    assert sweep2["created"] == 0  # Strict deduplication

    findings = (await client.get("/api/executives/alerts")).json()
    kinds = {f["alert_kind"] for f in findings}
    for expected in (
        "overdue_task",
        "blocked_okr",
        "overdue_okr",
        "department_bottleneck",
        "project_delay",
        "priority_change",
        "unassigned_work",
        "dependency_conflict",
        "emerging_risk",
        "resource_constraint",
        "opportunity",
    ):
        assert expected in kinds, f"Missing proactive finding kind: {expected}"
    for f in findings:
        assert f["confidence"] in ("high", "medium", "low")
        assert isinstance(f["evidence_refs"], list) and len(f["evidence_refs"]) > 0
        assert f["recommended_action"]
        assert f["responsible_role"]

    # CEO operational picture & daily/weekly reports never leak Personal items.
    pic = (await client.get("/api/executives/ceo/picture")).json()
    assert pic["company_health"]["delayed_projects"] >= 1
    assert pic["company_health"]["critical_findings"] >= 1
    assert "PERSONAL_PRIVATE_DIARY_XYZ" not in json.dumps(pic)
    assert "PERSONAL_SECRET_ERRAND_999" not in json.dumps(pic)

    daily = (await client.post("/api/executives/ceo/report", json={"kind": "daily_brief"})).json()
    weekly = (await client.post("/api/executives/ceo/report", json={"kind": "weekly_brief"})).json()
    assert daily["kind"] == "daily_brief"
    assert weekly["kind"] == "weekly_brief"
    assert "PERSONAL_PRIVATE_DIARY_XYZ" not in json.dumps(daily)

    # Command Center summary separates Personal & Company cleanly.
    cmd = (await client.get("/api/workspaces/command/summary")).json()
    assert cmd["company_operations"] is not None
    assert cmd["personal_overview"] is not None
    assert "PERSONAL_PRIVATE_DIARY_XYZ" not in json.dumps(cmd["company_operations"])
    assert "PERSONAL_PRIVATE_DIARY_XYZ" in json.dumps(cmd["personal_overview"])
    assert "Eldrion v2 Launch" in json.dumps(cmd["company_operations"])


async def test_5e_graduated_autonomy_security_locks_and_migration_1800(client):
    company_id = await _company_tenant_id(client)
    execs = (await client.get("/api/executives")).json()
    cso = next(e for e in execs if e["role_key"] == "cso")
    cfo = next(e for e in execs if e["role_key"] == "cfo")
    assert cso["active_revision"]["policy_domain"] == "security_policy"

    # Levels endpoint lists 0..4 and mandatory sensitive domains including security_policy.
    levels = (await client.get("/api/executives/autonomy/levels")).json()
    assert set(levels["levels"].keys()) == {"0", "1", "2", "3", "4"}
    assert "security_policy" in levels["mandatory_founder_categories"]

    # Sensitive executive (CFO / CSO) cannot be elevated to autonomous Level 2 or 3.
    bad_rev = await client.post(
        f"/api/executives/{cfo['id']}/revisions",
        json={"autonomy_level": 3, "change_note": "Attempt unsafe elevation"},
    )
    assert bad_rev.status_code == 403

    # Raw DB CHECK blocks disabling founder approval for security_policy decisions.
    with pytest.raises(CheckViolationError):
        await db.execute(
            """
            INSERT INTO exec_decisions (
                tenant_id, public_id, requesting_executive_id, category, title, requires_founder_approval
            )
            VALUES ($1, $2, $3, 'security_policy', 'Disable RBAC', false)
            """,
            company_id,
            f"dec_bad_{uuid4().hex[:8]}",
            UUID(cso["id"]),
        )

    # Server-side autonomy gate blocks sensitive domains & logs immutable audit entry.
    owner_id = await db.fetchval("SELECT owner_user_id FROM tenants WHERE id = $1", company_id)
    with pytest.raises(Forbidden):
        await autonomy.enforce_autonomy_gate(
            company_id,
            owner_id,
            executive_id=UUID(cfo["id"]),
            domain="finance",
            action_kind="wire_transfer",
            required_level=2,
        )
    blocked_audit = await db.fetchval(
        "SELECT count(*)::int FROM activity_log WHERE tenant_id = $1 AND action = 'autonomy.gate.blocked'",
        company_id,
    )
    assert blocked_audit >= 1

    # Policy supports Level 0 and Level 4 via API while keeping locked approval intact.
    policies = (await client.get(f"/api/workspaces/{company_id}/policies")).json()
    sec_pol = next(p for p in policies if p["domain"] == "security_policy")
    assert sec_pol["locked_approval"] is True
    unlocker = await client.patch(
        f"/api/workspaces/{company_id}/policies/{sec_pol['id']}",
        json={"autonomy_level": 4, "requires_human_approval": False},
    )
    assert unlocker.status_code == 403

    # Migration 1800 is strictly idempotent.
    sql = MIGRATION_1800.read_text(encoding="utf-8")
    await db.execute(sql)
    await db.execute(sql)
