"""Real-Postgres tests for Eldrion Phase 3: AI Executive Office, Departments, OKRs,
Bounded DAG Coordination, Disagreements, Founder Decision Center & Company-only isolation."""

from __future__ import annotations

import asyncio
from pathlib import Path
from uuid import uuid4

import asyncpg
import pytest

from demarly import db
from demarly.errors import Forbidden
from demarly.features.executives import service as exec_service

MIGRATION_1600 = Path(__file__).resolve().parents[3] / "db" / "migrations" / "1600_eldrion_executives.sql"


async def test_nine_executives_and_departments_seeded_and_blocked_in_personal(client):
    workspaces = (await client.get("/api/workspaces")).json()
    personal = next(w for w in workspaces if w["kind"] == "personal")
    company = next(w for w in workspaces if w["kind"] == "company")

    # Company gets all 9 executives and 9 departments
    await client.post(f"/api/workspaces/{company['id']}/activate")
    execs = (await client.get("/api/executives")).json()
    assert len(execs) == 9
    assert {e["role_key"] for e in execs} == {"ceo", "coo", "cto", "cfo", "cmo", "cpo", "cro", "cso", "chro"}
    depts = (await client.get("/api/executives/departments")).json()
    assert len(depts) == 9

    # Personal workspace is strictly FORBIDDEN from Executive Office API
    await client.post(f"/api/workspaces/{personal['id']}/activate")
    denied = await client.get("/api/executives")
    assert denied.status_code == 403
    assert denied.json()["error"]["code"] == "company_workspace_required"

    # DB trigger blocks inserting an executive into Personal even via raw SQL!
    with pytest.raises(asyncpg.CheckViolationError):
        await db.execute(
            """
            INSERT INTO exec_executives (tenant_id, role_key, title, display_name)
            VALUES ($1, 'ceo', 'CEO', 'Bad')
            """,
            personal["id"],
        )


async def test_zero_downtime_executive_revision_swap_preserves_org(client):
    execs = (await client.get("/api/executives")).json()
    cto = next(e for e in execs if e["role_key"] == "cto")
    original_dept = cto["department_id"]
    original_id = cto["id"]

    rev = await client.post(
        f"/api/executives/{cto['id']}/revisions",
        json={"mandate": "Updated CTO architecture mandate v2.", "model_profile_ref": "openrouter/claude-sonnet-next"},
    )
    assert rev.status_code == 200
    assert rev.json()["version"] == 2

    refreshed = next(e for e in (await client.get("/api/executives")).json() if e["role_key"] == "cto")
    assert refreshed["id"] == original_id
    assert refreshed["department_id"] == original_dept
    assert refreshed["active_revision"]["version"] == 2
    assert refreshed["active_revision"]["model_profile_ref"] == "openrouter/claude-sonnet-next"


async def test_dag_anti_cycle_depth_step_limits_and_delegation_auth(client):
    execs = {e["role_key"]: e for e in (await client.get("/api/executives")).json()}
    ceo, cto, cfo = execs["ceo"], execs["cto"], execs["cfo"]

    run = (
        await client.post(
            "/api/executives/coordination",
            json={
                "objective": "Launch AI product in India",
                "initiator_role": "ceo",
                "max_depth": 1,
                "max_steps": 2,
                "max_retries": 1,
            },
        )
    ).json()

    # Step 1: CEO -> CTO allowed (depth 0)
    s1 = await client.post(
        f"/api/executives/coordination/{run['id']}/steps",
        json={"from_executive_id": ceo["id"], "to_executive_id": cto["id"], "instruction": "Assess feasibility"},
    )
    assert s1.status_code == 201
    s1_id = s1.json()["id"]

    # Unauthorized delegation: CFO has empty can_delegate_to -> 403
    unauth = await client.post(
        f"/api/executives/coordination/{run['id']}/steps",
        json={"from_executive_id": cfo["id"], "to_executive_id": cto["id"], "instruction": "Unauthorized"},
    )
    assert unauth.status_code == 403
    assert unauth.json()["error"]["code"] == "delegation_not_permitted"

    # Circular delegation: CTO -> CEO blocked (depth 1, CEO already in delegation_path)
    cyc = await client.post(
        f"/api/executives/coordination/{run['id']}/steps",
        json={
            "parent_step_id": s1_id,
            "from_executive_id": cto["id"],
            "to_executive_id": ceo["id"],
            "instruction": "Loop back",
        },
    )
    assert cyc.status_code == 409
    assert cyc.json()["error"]["code"] == "circular_delegation"

    # Step 2: CTO -> COO allowed (depth 1, step 2 of 2)
    coo = execs["coo"]
    s2 = await client.post(
        f"/api/executives/coordination/{run['id']}/steps",
        json={
            "parent_step_id": s1_id,
            "from_executive_id": cto["id"],
            "to_executive_id": coo["id"],
            "instruction": "Align ops",
        },
    )
    assert s2.status_code == 201

    # Step 3 exceeds max_steps (2) -> 409
    over_steps = await client.post(
        f"/api/executives/coordination/{run['id']}/steps",
        json={"from_executive_id": ceo["id"], "to_executive_id": cfo["id"], "instruction": "Budget"},
    )
    assert over_steps.status_code == 409
    assert over_steps.json()["error"]["code"] == "step_limit_exceeded"

    # Separate run to verify explicit depth_limit_exceeded (max_depth=1, max_steps=5)
    depth_run = (
        await client.post(
            "/api/executives/coordination",
            json={
                "objective": "Depth boundary check",
                "initiator_role": "ceo",
                "max_depth": 1,
                "max_steps": 5,
                "max_retries": 0,
            },
        )
    ).json()
    d0_resp = await client.post(
        f"/api/executives/coordination/{depth_run['id']}/steps",
        json={"from_executive_id": ceo["id"], "to_executive_id": cto["id"], "instruction": "Depth 0"},
    )
    assert d0_resp.status_code == 201
    d0 = d0_resp.json()
    d1_resp = await client.post(
        f"/api/executives/coordination/{depth_run['id']}/steps",
        json={
            "parent_step_id": d0["id"],
            "from_executive_id": cto["id"],
            "to_executive_id": coo["id"],
            "instruction": "Depth 1",
        },
    )
    assert d1_resp.status_code == 201
    d1 = d1_resp.json()
    d2 = await client.post(
        f"/api/executives/coordination/{depth_run['id']}/steps",
        json={
            "parent_step_id": d1["id"],
            "from_executive_id": coo["id"],
            "to_executive_id": cfo["id"],
            "instruction": "Depth 2",
        },
    )
    assert d2.status_code == 409
    assert d2.json()["error"]["code"] == "depth_limit_exceeded"


async def test_agent_assignment_required_and_dispatches_real_demarly_handoff(client):
    execs = {e["role_key"]: e for e in (await client.get("/api/executives")).json()}
    cto = execs["cto"]
    eng_dept = next(d for d in (await client.get("/api/executives/departments")).json() if d["slug"] == "engineering")

    # Create a real Demarly agent in the company tenant
    agent = (
        await client.post(
            "/api/agents",
            json={"name": "Eng Worker", "title": "Engineer", "adapter_type": "mailbox"},
        )
    ).json()

    run = (await client.post("/api/executives/coordination", json={"objective": "Ship API"})).json()

    # Delegating BEFORE department assignment is forbidden!
    unassigned = await client.post(
        f"/api/executives/coordination/{run['id']}/steps",
        json={
            "from_executive_id": cto["id"],
            "to_agent_id": agent["id"],
            "instruction": "Audit DB",
            "dispatch_handoff": True,
        },
    )
    assert unassigned.status_code == 403
    assert unassigned.json()["error"]["code"] == "agent_not_assigned_to_department"

    # Assign agent explicitly to Engineering department
    assigned = await client.post(
        f"/api/executives/departments/{eng_dept['id']}/agents",
        json={"agent_id": agent["id"], "role_label": "Backend Engineer", "allowed_scopes": ["kb:read"]},
    )
    assert assigned.status_code == 201

    # Now CTO can delegate AND dispatch a real Demarly handoff!
    step = await client.post(
        f"/api/executives/coordination/{run['id']}/steps",
        json={
            "from_executive_id": cto["id"],
            "to_agent_id": agent["id"],
            "instruction": "Audit DB migrations",
            "dispatch_handoff": True,
        },
    )
    assert step.status_code == 201
    assert step.json()["handoff_id"] is not None
    assert step.json()["status"] == "delegated"


async def test_disagreement_detection_and_retry_escalation(client):
    execs = {e["role_key"]: e for e in (await client.get("/api/executives")).json()}
    run = (
        await client.post(
            "/api/executives/coordination",
            json={"objective": "Pricing pivot", "max_retries": 0},
        )
    ).json()
    s1 = (
        await client.post(
            f"/api/executives/coordination/{run['id']}/steps",
            json={
                "from_executive_id": execs["ceo"]["id"],
                "to_executive_id": execs["cfo"]["id"],
                "instruction": "Cost",
            },
        )
    ).json()

    # Blocking objection forces conflict status on both step & run
    res = (
        await client.post(
            f"/api/executives/coordination/steps/{s1['id']}/result",
            json={
                "status": "review_required",
                "position": "Delay launch",
                "blocking_objections": ["Runway impact exceeds threshold"],
            },
        )
    ).json()
    assert res["status"] == "conflict"
    runs = (await client.get("/api/executives/coordination")).json()
    assert next(r for r in runs if r["id"] == run["id"])["status"] == "conflict_detected"

    # Timeout with max_retries=0 escalates immediately
    s2 = (
        await client.post(
            f"/api/executives/coordination/{run['id']}/steps",
            json={
                "from_executive_id": execs["ceo"]["id"],
                "to_executive_id": execs["cmo"]["id"],
                "instruction": "Brief",
            },
        )
    ).json()
    esc = (
        await client.post(
            f"/api/executives/coordination/steps/{s2['id']}/result",
            json={"status": "timed_out", "error": "Agent did not respond"},
        )
    ).json()
    assert esc["status"] == "escalated"


async def test_decision_center_sensitive_lock_and_founder_authority(client):
    execs = {e["role_key"]: e for e in (await client.get("/api/executives")).json()}
    cfo = execs["cfo"]

    # Trying to create a finance decision with requires_founder_approval=False is forced to True!
    dec = (
        await client.post(
            "/api/executives/decisions",
            json={
                "requesting_executive_id": cfo["id"],
                "category": "finance",
                "title": "Q2 Cloud Budget",
                "requires_founder_approval": False,
                "estimated_cost_usd": "5000.00",
            },
        )
    ).json()
    assert dec["requires_founder_approval"] is True

    # Raw SQL trying to disable founder approval on sensitive category MUST fail!
    with pytest.raises(asyncpg.CheckViolationError):
        await db.execute("UPDATE exec_decisions SET requires_founder_approval = false WHERE id = $1", dec["id"])

    # Non-owner cannot approve decisions!
    company_id = await db.fetchval("SELECT id FROM tenants WHERE kind = 'company' ORDER BY created_at LIMIT 1")
    non_owner = await db.fetchval(
        "INSERT INTO users (email, name) VALUES ($1, 'Staff') RETURNING id",
        f"staff-{uuid4().hex[:6]}@eldrion.test",
    )
    with pytest.raises(Forbidden):
        await exec_service.decide_decision(company_id, non_owner, dec["id"], decision="approved")

    # Founder CAN approve and record rationale
    ok = await client.post(
        f"/api/executives/decisions/{dec['id']}/decide",
        json={"decision": "approved", "founder_rationale": "Within Q2 reserve."},
    )
    assert ok.status_code == 200
    assert ok.json()["status"] == "approved"


async def test_evidence_based_okrs_reports_and_migration_1600_idempotency(client):
    workspaces = (await client.get("/api/workspaces")).json()
    personal = next(w for w in workspaces if w["kind"] == "personal")
    company = next(w for w in workspaces if w["kind"] == "company")

    # Store private personal secret memory
    await client.post(f"/api/workspaces/{personal['id']}/activate")
    await client.post(
        "/api/intelligence/memories",
        json={"title": "Private Diary", "body": "exec-no-leak-777", "provenance": "user_provided"},
    )
    await client.post(f"/api/workspaces/{company['id']}/activate")

    depts = (await client.get("/api/executives/departments")).json()
    execs = {e["role_key"]: e for e in (await client.get("/api/executives")).json()}

    obj = (
        await client.post(
            "/api/executives/objectives",
            json={"department_id": depts[0]["id"], "title": "Ship Phase 3"},
        )
    ).json()
    # Cannot mark objective achieved without evidence!
    no_ev = await client.patch(f"/api/executives/objectives/{obj['id']}", json={"status": "achieved"})
    assert no_ev.status_code == 400
    with_ev = await client.patch(
        f"/api/executives/objectives/{obj['id']}",
        json={"status": "achieved", "evidence_summary": "All tests green in CI."},
    )
    assert with_ev.status_code == 200

    # Generate CEO report querying for personal secret -> MUST NOT leak!
    rpt = (
        await client.post(
            "/api/executives/reports",
            json={"executive_id": execs["ceo"]["id"], "period": "2027-Q1", "query": "exec-no-leak-777"},
        )
    ).json()
    assert "exec-no-leak-777" not in rpt["context_snapshot"]

    sql = await asyncio.to_thread(MIGRATION_1600.read_text, encoding="utf-8")
    await db.execute(sql)


async def test_cross_tenant_executive_isolation(client):
    """Another company tenant's rows cannot be read, modified, or referenced."""
    from demarly.errors import NotFound

    execs = {e["role_key"]: e for e in (await client.get("/api/executives")).json()}
    depts = (await client.get("/api/executives/departments")).json()
    obj = (
        await client.post(
            "/api/executives/objectives",
            json={"department_id": depts[0]["id"], "title": "Tenant A Objective"},
        )
    ).json()
    dec = (
        await client.post(
            "/api/executives/decisions",
            json={
                "requesting_executive_id": execs["ceo"]["id"],
                "category": "strategy",
                "title": "Tenant A Decision",
            },
        )
    ).json()
    run = (
        await client.post(
            "/api/executives/coordination",
            json={"objective": "Tenant A Run"},
        )
    ).json()

    other_owner = await db.fetchval(
        "INSERT INTO users (email, name) VALUES ($1, 'Other') RETURNING id",
        f"other-{uuid4().hex[:6]}@example.test",
    )
    other_tenant = await db.fetchval(
        "INSERT INTO tenants (name, slug, kind, owner_user_id) VALUES ('Other Co', $1, 'company', $2) RETURNING id",
        f"other-{uuid4().hex[:6]}",
        other_owner,
    )
    await exec_service.ensure_executive_office(other_tenant, other_owner)

    # Tenant B cannot see Tenant A's objectives, runs, or decisions
    assert await exec_service.list_objectives(other_tenant) == []
    assert await exec_service.list_coordination_runs(other_tenant) == []
    assert (await exec_service.list_decision_center(other_tenant))["decisions"] == []

    # Tenant B cannot update Tenant A's objective or decide Tenant A's decision
    with pytest.raises(NotFound):
        await exec_service.update_objective(other_tenant, obj["id"], {"risks": "hijack"})
    with pytest.raises(NotFound):
        await exec_service.decide_decision(other_tenant, other_owner, dec["id"], decision="approved")
    with pytest.raises(NotFound):
        await exec_service.add_coordination_step(
            other_tenant,
            other_owner,
            run["id"],
            {
                "from_executive_id": execs["ceo"]["id"],
                "to_executive_id": execs["cto"]["id"],
                "instruction": "Cross-tenant step",
            },
        )

    # Verify Tenant A's rows remain untouched
    assert (await exec_service.list_decision_center(
        await db.fetchval("SELECT tenant_id FROM exec_decisions WHERE id = $1", dec["id"])
    ))["decisions"][0]["status"] == "pending"
