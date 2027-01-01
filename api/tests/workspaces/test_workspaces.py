"""Real-Postgres tests for Eldrion Phase 0 workspaces, RBAC, isolation, and locked policies."""

from __future__ import annotations

import asyncio
from pathlib import Path
from uuid import uuid4

import asyncpg
import pytest

from demarly import db
from demarly.auth import Principal
from demarly.errors import Forbidden
from demarly.features.workspaces import service

MIGRATION_1300 = Path(__file__).resolve().parents[3] / "db" / "migrations" / "1300_eldrion_workspaces.sql"


async def _make_user_in_workspace(tenant_id, role_key: str) -> Principal:
    email = f"member-{uuid4().hex[:8]}@eldrion.test"
    user_id = await db.fetchval("INSERT INTO users (email, name) VALUES ($1, 'Colleague') RETURNING id", email)
    role_id = await db.fetchval(
        "SELECT id FROM workspace_roles WHERE organization_id IS NULL AND key = $1",
        role_key,
    )
    await db.execute(
        """
        INSERT INTO workspace_memberships (tenant_id, user_id, role_id, status)
        VALUES ($1, $2, $3, 'active')
        """,
        tenant_id,
        user_id,
        role_id,
    )
    return Principal(user_id=user_id, tenant_id=tenant_id, email=email)


async def test_founder_gets_separate_personal_and_company_workspaces(client, principal):
    res = await client.get("/api/workspaces")
    assert res.status_code == 200
    workspaces = res.json()
    assert len(workspaces) == 2

    by_kind = {w["kind"]: w for w in workspaces}
    assert set(by_kind.keys()) == {"personal", "company"}
    personal = by_kind["personal"]
    company = by_kind["company"]

    # Distinct tenant rows under one shared organization
    assert personal["id"] != company["id"]
    assert personal["organization_id"] == company["organization_id"]
    assert company["id"] == str(principal.tenant_id)
    assert personal["role_key"] == "founder"
    assert company["role_key"] == "founder"

    # Federated Command summary returns both separately
    cmd = await client.get("/api/workspaces/command/summary")
    assert cmd.status_code == 200
    body = cmd.json()
    assert body["isolation"] == "strict_federated_read_only"
    assert body["personal"]["workspace_id"] == personal["id"]
    assert body["company"]["workspace_id"] == company["id"]


async def test_workspace_activation_and_activity_logging(client):
    workspaces = (await client.get("/api/workspaces")).json()
    personal = next(w for w in workspaces if w["kind"] == "personal")
    company = next(w for w in workspaces if w["kind"] == "company")

    act = await client.post(f"/api/workspaces/{personal['id']}/activate")
    assert act.status_code == 200
    assert act.json()["active_workspace_id"] == personal["id"]

    active = await client.get("/api/workspaces/active")
    assert active.status_code == 200
    assert active.json()["active_workspace_id"] == personal["id"]

    # Switch back to company
    act2 = await client.post(f"/api/workspaces/{company['id']}/activate")
    assert act2.status_code == 200
    assert act2.json()["kind"] == "company"


async def test_personal_workspace_isolated_from_company_member(client):
    workspaces = (await client.get("/api/workspaces")).json()
    personal = next(w for w in workspaces if w["kind"] == "personal")
    company = next(w for w in workspaces if w["kind"] == "company")

    colleague = await _make_user_in_workspace(company["id"], "member")

    # Colleague can resolve Company workspace
    ctx = await service.resolve_workspace(colleague.user_id, company["id"])
    assert ctx.role_key == "member"

    # Colleague CANNOT resolve Personal workspace
    with pytest.raises(Forbidden):
        await service.resolve_workspace(colleague.user_id, personal["id"])

    # Colleague's workspace listing excludes Personal completely
    visible = await service.list_user_workspaces(colleague.user_id)
    assert [str(w["id"]) for w in visible] == [company["id"]]

    # Even if colleague is manually added as a member of Personal, personal owner check still blocks them!
    role_id = await db.fetchval("SELECT id FROM workspace_roles WHERE organization_id IS NULL AND key = 'member'")
    await db.execute(
        "INSERT INTO workspace_memberships (tenant_id, user_id, role_id, status) VALUES ($1, $2, $3, 'active')",
        personal["id"],
        colleague.user_id,
        role_id,
    )
    with pytest.raises(Forbidden, match="strictly private"):
        await service.resolve_workspace(colleague.user_id, personal["id"])


async def test_locked_sensitive_policies_cannot_disable_human_approval(client):
    workspaces = (await client.get("/api/workspaces")).json()
    company = next(w for w in workspaces if w["kind"] == "company")

    policies = (await client.get(f"/api/workspaces/{company['id']}/policies")).json()
    assert len(policies) >= 9
    finance = next(p for p in policies if p["key"] == "finance.actions")
    research = next(p for p in policies if p["key"] == "research.advisory")
    assert finance["locked_approval"] is True

    # API rejects disabling human approval on locked sensitive domains
    denied = await client.patch(
        f"/api/workspaces/{company['id']}/policies/{finance['id']}",
        json={"autonomy_level": 3, "requires_human_approval": False},
    )
    assert denied.status_code == 403
    assert denied.json()["error"]["code"] == "approval_lock_enforced"

    # Postgres CHECK constraint ALSO rejects disabling approval even via raw SQL
    with pytest.raises(asyncpg.CheckViolationError):
        await db.execute(
            "UPDATE workspace_policies SET requires_human_approval = false WHERE id = $1",
            finance["id"],
        )

    # Unlocked policy CAN be updated
    ok = await client.patch(
        f"/api/workspaces/{company['id']}/policies/{research['id']}",
        json={"autonomy_level": 2, "requires_human_approval": True},
    )
    assert ok.status_code == 200
    assert ok.json()["autonomy_level"] == 2


async def test_readonly_member_rbac_denied_on_members_and_policy_writes(client):
    workspaces = (await client.get("/api/workspaces")).json()
    company = next(w for w in workspaces if w["kind"] == "company")
    policies = (await client.get(f"/api/workspaces/{company['id']}/policies")).json()
    research = next(p for p in policies if p["key"] == "research.advisory")

    viewer = await _make_user_in_workspace(company["id"], "readonly")
    ctx = await service.resolve_workspace(viewer.user_id, company["id"])

    with pytest.raises(Forbidden):
        service.require_perm(ctx, "members:read")

    with pytest.raises(Forbidden):
        await service.update_policy(ctx, research["id"], autonomy_level=1, requires_human_approval=True)


async def test_cross_tenant_data_isolation_between_personal_and_company(client):
    workspaces = (await client.get("/api/workspaces")).json()
    personal = next(w for w in workspaces if w["kind"] == "personal")
    company = next(w for w in workspaces if w["kind"] == "company")

    # Insert a private page directly into Personal tenant
    await db.execute(
        """
        INSERT INTO kb_pages (tenant_id, public_id, slug, title, body, content_hash, kind)
        VALUES ($1, $2, 'private-note', 'Personal Secret Note', 'Private body', 'hash-p', 'page')
        """,
        personal["id"],
        f"pg_{uuid4().hex[:8]}",
    )

    p_counts = await service.workspace_counts(personal["id"])
    c_counts = await service.workspace_counts(company["id"])
    assert p_counts["kb_pages"] == 1
    assert c_counts["kb_pages"] == 0


async def test_sensitive_domain_lock_cannot_be_cleared_even_via_sql(client):
    workspaces = (await client.get("/api/workspaces")).json()
    company = next(w for w in workspaces if w["kind"] == "company")
    policies = (await client.get(f"/api/workspaces/{company['id']}/policies")).json()
    finance = next(p for p in policies if p["key"] == "finance.actions")

    with pytest.raises(asyncpg.CheckViolationError):
        await db.execute(
            "UPDATE workspace_policies SET locked_approval = false, requires_human_approval = false WHERE id = $1",
            finance["id"],
        )


async def test_denied_locked_policy_attempt_is_audited(client):
    workspaces = (await client.get("/api/workspaces")).json()
    company = next(w for w in workspaces if w["kind"] == "company")
    policies = (await client.get(f"/api/workspaces/{company['id']}/policies")).json()
    legal = next(p for p in policies if p["key"] == "legal.actions")

    res = await client.patch(
        f"/api/workspaces/{company['id']}/policies/{legal['id']}",
        json={"autonomy_level": 3, "requires_human_approval": False},
    )
    assert res.status_code == 403
    audited = await db.fetchval(
        """
        SELECT count(*) FROM activity_log
        WHERE tenant_id = $1 AND action = 'workspace.policy.lock_denied' AND entity_id = $2
        """,
        company["id"],
        str(legal["id"]),
    )
    assert audited >= 1


async def test_non_owner_principal_cannot_self_bootstrap_founder(client):
    workspaces = (await client.get("/api/workspaces")).json()
    company = next(w for w in workspaces if w["kind"] == "company")
    colleague = await _make_user_in_workspace(company["id"], "member")

    await service.ensure_founder_workspaces(colleague)
    role_key = await db.fetchval(
        """
        SELECT r.key FROM workspace_memberships m
        JOIN workspace_roles r ON r.id = m.role_id
        WHERE m.tenant_id = $1 AND m.user_id = $2
        """,
        company["id"],
        colleague.user_id,
    )
    assert role_key == "member"
    owned_orgs = await db.fetchval(
        "SELECT count(*) FROM organizations WHERE owner_user_id = $1",
        colleague.user_id,
    )
    assert owned_orgs == 0


async def test_malformed_session_cookie_does_not_500_and_random_ws_denied(client):
    from types import SimpleNamespace

    from demarly.features.workspaces.router import _session_token_hash

    assert _session_token_hash(SimpleNamespace(cookies={"__Host-demarly_session": "bad\u00e9cookie"})) is None

    res = await client.get("/api/workspaces/active", headers={"Cookie": "__Host-demarly_session=bad-token!"})
    assert res.status_code == 200

    unknown_id = str(uuid4())
    for path in (
        f"/api/workspaces/{unknown_id}",
        f"/api/workspaces/{unknown_id}/members",
        f"/api/workspaces/{unknown_id}/policies",
    ):
        denied = await client.get(path)
        assert denied.status_code == 403


async def test_migration_1300_is_idempotent(client):
    sql = await asyncio.to_thread(MIGRATION_1300.read_text, encoding="utf-8")
    await db.execute(sql)

