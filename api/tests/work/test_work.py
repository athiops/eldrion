"""Real-Postgres tests for Eldrion Phase 1: work entities, cycles, active-workspace switching & isolation."""

from __future__ import annotations

import asyncio
from pathlib import Path
from uuid import uuid4

import asyncpg
import pytest

from demarly import db
from demarly.core import links

MIGRATION_1400 = Path(__file__).resolve().parents[3] / "db" / "migrations" / "1400_eldrion_work.sql"


async def test_active_workspace_switches_existing_routes_and_blocks_forged_cookie(client, principal):
    workspaces = (await client.get("/api/workspaces")).json()
    personal = next(w for w in workspaces if w["kind"] == "personal")
    company = next(w for w in workspaces if w["kind"] == "company")

    # Create a project in Company (default active)
    c_proj = (
        await client.post("/api/work/projects", json={"title": "Eldrion Platform", "kind": "product"})
    ).json()
    assert c_proj["title"] == "Eldrion Platform"

    # Switch active workspace to Personal via cookie-backed endpoint
    act = await client.post(f"/api/workspaces/{personal['id']}/activate")
    assert act.status_code == 200
    assert act.json()["kind"] == "personal"

    # /api/work/projects now sees ZERO Company projects!
    p_list = (await client.get("/api/work/projects")).json()
    assert p_list == []

    # Direct read/update/delete of Company project while in Personal MUST return 404
    assert (await client.get(f"/api/work/projects/{c_proj['id']}")).status_code == 404
    assert (await client.patch(f"/api/work/projects/{c_proj['id']}", json={"title": "Hacked"})).status_code == 404
    assert (await client.delete(f"/api/work/projects/{c_proj['id']}")).status_code == 404

    # Create a Private project in Personal
    p_proj = (
        await client.post("/api/work/projects", json={"title": "Private AI Reading", "kind": "research"})
    ).json()

    # Existing Demarly /api/me reflects Personal tenant while switched!
    me = (await client.get("/api/me")).json()
    assert me["tenant"]["id"] == personal["id"]

    # Forged cookie pointing to an unauthorized random tenant falls back safely to primary tenant
    other_owner = await db.fetchval(
        "INSERT INTO users (email, name) VALUES ($1, 'Stranger') RETURNING id",
        f"stranger-{uuid4().hex[:6]}@example.test",
    )
    other_tenant = await db.fetchval(
        "INSERT INTO tenants (name, slug, owner_user_id) VALUES ('Other Org', $1, $2) RETURNING id",
        f"other-{uuid4().hex[:6]}",
        other_owner,
    )
    client.cookies.set("eldrion_workspace", str(other_tenant))
    me_forged = (await client.get("/api/me")).json()
    assert me_forged["tenant"]["id"] == company["id"]

    # Switch back to Company: Personal project is completely hidden!
    await client.post(f"/api/workspaces/{company['id']}/activate")
    c_list = (await client.get("/api/work/projects")).json()
    assert [p["id"] for p in c_list] == [c_proj["id"]]
    assert (await client.get(f"/api/work/projects/{p_proj['id']}")).status_code == 404

    # Federated Command summary shows real isolated counts per workspace
    cmd = (await client.get("/api/workspaces/command/summary")).json()
    assert cmd["company"]["counts"]["active_projects"] == 1
    assert cmd["personal"]["counts"]["active_projects"] == 1


async def test_mcp_link_context_stays_pinned_regardless_of_active_workspace(client, principal):
    workspaces = (await client.get("/api/workspaces")).json()
    personal = next(w for w in workspaces if w["kind"] == "personal")
    company = next(w for w in workspaces if w["kind"] == "company")

    link = await links.create_link(
        company["id"],
        kind="custom",
        label="Company Bot",
        scopes=["kb:read"],
    )
    _, plaintext = await links.mint_token(company["id"], link["id"], name="tok")

    # Even while user's browser cookie is set to Personal, MCP link resolves strictly to Company!
    await client.post(f"/api/workspaces/{personal['id']}/activate")
    verified = await links.verify_token(link["public_id"], plaintext)
    assert verified is not None
    assert str(verified.tenant_id) == company["id"]


async def test_projects_milestones_tasks_and_circular_dependency_prevention(client):
    proj = (
        await client.post(
            "/api/work/projects",
            json={"title": "Launch Core", "kind": "product", "priority": "high"},
        )
    ).json()
    ms = (
        await client.post(
            f"/api/work/projects/{proj['id']}/milestones",
            json={"title": "Beta Cut"},
        )
    ).json()
    t1 = (
        await client.post(
            "/api/work/tasks",
            json={"title": "Design schema", "project_id": proj["id"], "milestone_id": ms["id"]},
        )
    ).json()
    t2 = (
        await client.post(
            "/api/work/tasks",
            json={"title": "Build API", "project_id": proj["id"]},
        )
    ).json()
    t3 = (
        await client.post(
            "/api/work/tasks",
            json={"title": "Ship UI", "project_id": proj["id"]},
        )
    ).json()

    # t2 depends on t1, t3 depends on t2
    assert (
        await client.post(f"/api/work/tasks/{t2['id']}/dependencies", json={"depends_on_task_id": t1["id"]})
    ).status_code == 204
    assert (
        await client.post(f"/api/work/tasks/{t3['id']}/dependencies", json={"depends_on_task_id": t2["id"]})
    ).status_code == 204

    # Self-dependency blocked
    self_res = await client.post(f"/api/work/tasks/{t1['id']}/dependencies", json={"depends_on_task_id": t1["id"]})
    assert self_res.status_code == 409
    assert self_res.json()["error"]["code"] == "circular_dependency"

    # Transitive cycle t1 -> t3 blocked!
    cyc_res = await client.post(f"/api/work/tasks/{t1['id']}/dependencies", json={"depends_on_task_id": t3["id"]})
    assert cyc_res.status_code == 409
    assert cyc_res.json()["error"]["code"] == "circular_dependency"

    # Completing t1 updates project progress counts accurately
    upd = await client.patch(f"/api/work/tasks/{t1['id']}", json={"status": "done"})
    assert upd.status_code == 200
    assert upd.json()["completed_at"] is not None

    refreshed = (await client.get(f"/api/work/projects/{proj['id']}")).json()
    assert refreshed["task_total"] == 3
    assert refreshed["task_done"] == 1


async def test_daily_research_learning_items_and_url_validation(client):
    focus = (await client.post("/api/work/daily", json={"title": "Review roadmap", "item_kind": "focus"})).json()
    assert focus["completed_at"] is None

    done = (await client.patch(f"/api/work/daily/{focus['id']}", json={"completed": True})).json()
    assert done["completed_at"] is not None

    # Unsafe javascript: URL rejected
    bad_url = await client.post(
        "/api/work/daily",
        json={"title": "Paper", "item_kind": "research", "source_url": "javascript:alert(1)"},
    )
    assert bad_url.status_code == 400

    paper = (
        await client.post(
            "/api/work/daily",
            json={
                "title": "Attention Is All You Need",
                "item_kind": "research",
                "source_url": "https://arxiv.org/abs/1706.03762",
            },
        )
    ).json()
    assert paper["source_url"] == "https://arxiv.org/abs/1706.03762"

    ov = (await client.get("/api/work/overview")).json()
    assert ov["research_items"] == 1
    assert ov["focus_today_open"] == 0


async def test_composite_fk_delete_set_null_preserves_tenant_and_tasks(client):
    proj = (await client.post("/api/work/projects", json={"title": "Temp Project"})).json()
    task = (await client.post("/api/work/tasks", json={"title": "Orphanable Task", "project_id": proj["id"]})).json()
    daily = (
        await client.post(
            "/api/work/daily",
            json={"title": "Focus on task", "item_kind": "focus", "task_id": task["id"]},
        )
    ).json()

    # Deleting project MUST NOT fail with NotNullViolation on tenant_id; task survives with project_id=None
    assert (await client.delete(f"/api/work/projects/{proj['id']}")).status_code == 204
    remaining = [t for t in (await client.get("/api/work/tasks")).json() if t["id"] == task["id"]]
    assert len(remaining) == 1
    assert remaining[0]["project_id"] is None

    # Deleting task MUST preserve daily item with task_id=None
    assert (await client.delete(f"/api/work/tasks/{task['id']}")).status_code == 204
    daily_rows = [d for d in (await client.get("/api/work/daily")).json() if d["id"] == daily["id"]]
    assert len(daily_rows) == 1
    assert daily_rows[0]["task_id"] is None


async def test_cross_tenant_composite_fk_and_migration_1400_idempotency(client):
    workspaces = (await client.get("/api/workspaces")).json()
    personal = next(w for w in workspaces if w["kind"] == "personal")
    company = next(w for w in workspaces if w["kind"] == "company")

    p_proj_id = await db.fetchval(
        "INSERT INTO work_projects (tenant_id, public_id, title) VALUES ($1, $2, 'P') RETURNING id",
        personal["id"],
        f"prj_{uuid4().hex[:8]}",
    )
    # Raw SQL trying to link a Company task to a Personal project must fail inside Postgres
    with pytest.raises(asyncpg.ForeignKeyViolationError):
        await db.execute(
            "INSERT INTO work_tasks (tenant_id, public_id, project_id, title) VALUES ($1, $2, $3, 'Cross')",
            company["id"],
            f"tsk_{uuid4().hex[:8]}",
            p_proj_id,
        )

    sql = await asyncio.to_thread(MIGRATION_1400.read_text, encoding="utf-8")
    await db.execute(sql)
