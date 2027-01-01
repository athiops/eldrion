"""REST routes for Eldrion multi-workspace management, Command summary, and governance policies."""

from __future__ import annotations

import hashlib
import re
from datetime import date, timedelta
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Request, Response

from demarly import db
from demarly.activity import log_activity
from demarly.auth import Principal, current_principal
from demarly.errors import Forbidden
from demarly.password_auth import SESSION_COOKIE

from . import service
from .schemas import (
    ActiveWorkspaceOut,
    CommandOperationsSummary,
    CommandPersonalSummary,
    CommandSummaryOut,
    CommandWorkspaceCard,
    MemberOut,
    PolicyOut,
    PolicyPatch,
    WorkspaceCounts,
    WorkspaceDetail,
    WorkspaceSummary,
)

router = APIRouter(prefix="/workspaces", tags=["workspaces"])
Owner = Annotated[Principal, Depends(current_principal)]

ACTIVE_WORKSPACE_COOKIE = "eldrion_workspace"
_SESSION_TOKEN_RE = re.compile(r"^[A-Za-z0-9_-]{43}$")


def _session_token_hash(request: Request) -> bytes | None:
    raw = request.cookies.get(SESSION_COOKIE)
    if not raw or not _SESSION_TOKEN_RE.match(raw):
        return None
    return hashlib.sha256(raw.encode("ascii")).digest()


async def _active_workspace_id(request: Request, principal: Principal, workspaces: list[dict]) -> UUID:
    if not workspaces:
        raise Forbidden("No accessible workspaces found.", code="workspace_forbidden")
    allowed_ids = {w["id"] for w in workspaces}
    # 1. Check password-mode session record if present.
    token_hash = _session_token_hash(request)
    if token_hash is not None:
        stored = await db.fetchval(
            "SELECT active_tenant_id FROM owner_sessions WHERE tenant_id = $1 AND token_hash = $2",
            principal.primary_tenant_id,
            token_hash,
        )
        if stored in allowed_ids:
            return stored
    # 2. Check workspace cookie (validated strictly against authorized DB memberships).
    cookie_val = request.cookies.get(ACTIVE_WORKSPACE_COOKIE)
    if cookie_val:
        try:
            candidate = UUID(cookie_val)
            if candidate in allowed_ids:
                return candidate
        except ValueError:
            pass
    # 3. Default to the company workspace (or first authorized workspace).
    for ws in workspaces:
        if ws["kind"] == "company":
            return ws["id"]
    return workspaces[0]["id"]


def _to_summary(row: dict, active_id: UUID) -> WorkspaceSummary:
    return WorkspaceSummary(
        id=row["id"],
        organization_id=row["organization_id"],
        organization_name=row["organization_name"],
        kind=row["kind"],
        name=row["name"],
        slug=row["slug"],
        timezone=row["timezone"],
        role_key=row["role_key"],
        role_name=row["role_name"],
        permissions=list(row["permissions"]),
        is_active=(row["id"] == active_id),
    )


@router.get("", response_model=list[WorkspaceSummary])
async def list_workspaces(request: Request, principal: Owner) -> list[WorkspaceSummary]:
    await service.ensure_founder_workspaces(principal)
    rows = await service.list_user_workspaces(principal.user_id)
    active_id = await _active_workspace_id(request, principal, rows)
    return [_to_summary(r, active_id) for r in rows]


@router.get("/active", response_model=ActiveWorkspaceOut)
async def get_active_workspace(request: Request, principal: Owner) -> ActiveWorkspaceOut:
    await service.ensure_founder_workspaces(principal)
    rows = await service.list_user_workspaces(principal.user_id)
    active_id = await _active_workspace_id(request, principal, rows)
    current = next(r for r in rows if r["id"] == active_id)
    return ActiveWorkspaceOut(
        active_workspace_id=current["id"],
        kind=current["kind"],
        name=current["name"],
        role_key=current["role_key"],
    )


@router.get("/command/summary", response_model=CommandSummaryOut)
async def command_summary(principal: Owner) -> CommandSummaryOut:
    """Federated read-only summary: queries each authorized workspace separately."""
    await service.ensure_founder_workspaces(principal)
    rows = await service.list_user_workspaces(principal.user_id)
    personal: CommandWorkspaceCard | None = None
    company: CommandWorkspaceCard | None = None
    company_ops: CommandOperationsSummary | None = None
    personal_ov: CommandPersonalSummary | None = None
    org_name = service.DEFAULT_ORG_NAME
    today = date.today()
    soon = today + timedelta(days=14)

    for row in rows:
        if "workspace:read" not in row["permissions"]:
            continue
        org_name = row["organization_name"]
        tid = row["id"]
        counts = WorkspaceCounts(**(await service.workspace_counts(tid)))
        card = CommandWorkspaceCard(
            workspace_id=tid,
            name=row["name"],
            slug=row["slug"],
            kind=row["kind"],
            role_key=row["role_key"],
            counts=counts,
        )
        if row["kind"] == "personal":
            personal = card
            focus = await db.fetch(
                """
                SELECT id, title, item_kind, day_date FROM work_daily_items
                WHERE tenant_id = $1 AND completed_at IS NULL AND item_kind IN ('focus', 'reminder')
                ORDER BY day_date ASC, created_at DESC LIMIT 6
                """,
                tid,
            )
            p_deadlines = await db.fetch(
                """
                SELECT title, due_date, status FROM work_tasks
                WHERE tenant_id = $1 AND status NOT IN ('done', 'cancelled')
                  AND due_date BETWEEN $2 AND $3
                ORDER BY due_date ASC LIMIT 6
                """,
                tid,
                today,
                soon,
            )
            personal_ov = CommandPersonalSummary(
                focus_open=[
                    {
                        "id": str(f["id"]),
                        "title": f["title"],
                        "item_kind": f["item_kind"],
                        "day_date": str(f["day_date"]),
                    }
                    for f in focus
                ],
                upcoming_deadlines=[
                    {"title": d["title"], "due_date": str(d["due_date"]), "status": d["status"]}
                    for d in p_deadlines
                ],
            )
        elif row["kind"] == "company":
            company = card
            priorities = await db.fetch(
                """
                SELECT o.id, o.title, o.status, o.due_date, d.name AS department_name
                FROM dept_objectives o
                JOIN dept_departments d ON d.tenant_id = o.tenant_id AND d.id = o.department_id
                WHERE o.tenant_id = $1 AND o.archived_at IS NULL
                  AND o.status IN ('active', 'at_risk', 'blocked')
                ORDER BY CASE o.status WHEN 'blocked' THEN 0 WHEN 'at_risk' THEN 1 ELSE 2 END,
                         o.due_date NULLS LAST
                LIMIT 6
                """,
                tid,
            )
            projects = await db.fetch(
                """
                SELECT id, title, status, priority, target_date FROM work_projects
                WHERE tenant_id = $1 AND status = 'active'
                ORDER BY CASE priority WHEN 'critical' THEN 0 WHEN 'high' THEN 1 ELSE 2 END,
                         target_date NULLS LAST
                LIMIT 6
                """,
                tid,
            )
            open_handoffs = int(
                await db.fetchval(
                    """
                    SELECT count(*)::int FROM handoffs
                    WHERE tenant_id = $1
                      AND state IN ('queued', 'sent', 'accepted', 'working', 'needs_input')
                    """,
                    tid,
                )
            )
            busy_agents = int(
                await db.fetchval(
                    """
                    SELECT count(DISTINCT agent_id)::int FROM handoffs
                    WHERE tenant_id = $1
                      AND state IN ('queued', 'sent', 'accepted', 'working', 'needs_input')
                    """,
                    tid,
                )
            )
            pending_decisions = int(
                await db.fetchval(
                    "SELECT count(*)::int FROM exec_decisions WHERE tenant_id = $1 AND status = 'pending'",
                    tid,
                )
            )
            alerts = await db.fetch(
                """
                SELECT id, alert_kind, severity, title, recommended_action, requires_founder_approval
                FROM exec_operational_alerts
                WHERE tenant_id = $1 AND resolved_at IS NULL
                ORDER BY CASE severity WHEN 'critical' THEN 0 WHEN 'warning' THEN 1 ELSE 2 END,
                         created_at DESC
                LIMIT 6
                """,
                tid,
            )
            deliverables = await db.fetch(
                """
                SELECT id, kind, title, status, created_at FROM exec_deliverables
                WHERE tenant_id = $1 ORDER BY created_at DESC LIMIT 5
                """,
                tid,
            )
            deadlines = await db.fetch(
                """
                SELECT 'task' AS kind, title, due_date, status FROM work_tasks
                WHERE tenant_id = $1 AND status NOT IN ('done', 'cancelled')
                  AND due_date BETWEEN $2 AND $3
                UNION ALL
                SELECT 'milestone' AS kind, title, due_date, status FROM work_milestones
                WHERE tenant_id = $1 AND status = 'open'
                  AND due_date BETWEEN $2 AND $3
                UNION ALL
                SELECT 'objective' AS kind, title, due_date, status FROM dept_objectives
                WHERE tenant_id = $1 AND archived_at IS NULL
                  AND status NOT IN ('achieved', 'missed')
                  AND due_date BETWEEN $2 AND $3
                ORDER BY due_date ASC LIMIT 8
                """,
                tid,
                today,
                soon,
            )
            company_ops = CommandOperationsSummary(
                priorities=[
                    {
                        "id": str(p["id"]),
                        "title": p["title"],
                        "status": p["status"],
                        "department_name": p["department_name"],
                        "due_date": str(p["due_date"]) if p["due_date"] else None,
                    }
                    for p in priorities
                ],
                active_projects=[
                    {
                        "id": str(p["id"]),
                        "title": p["title"],
                        "status": p["status"],
                        "priority": p["priority"],
                        "target_date": str(p["target_date"]) if p["target_date"] else None,
                    }
                    for p in projects
                ],
                workforce={
                    "total_agents": counts.agents,
                    "busy_agents": busy_agents,
                    "open_handoffs": open_handoffs,
                },
                pending_decisions=pending_decisions,
                pending_connector_approvals=counts.pending_approvals,
                alerts=[
                    {
                        "id": str(a["id"]),
                        "alert_kind": a["alert_kind"],
                        "severity": a["severity"],
                        "title": a["title"],
                        "recommended_action": a["recommended_action"],
                        "requires_founder_approval": a["requires_founder_approval"],
                    }
                    for a in alerts
                ],
                recent_deliverables=[
                    {
                        "id": str(d["id"]),
                        "kind": d["kind"],
                        "title": d["title"],
                        "status": d["status"],
                        "created_at": d["created_at"].isoformat(),
                    }
                    for d in deliverables
                ],
                upcoming_deadlines=[
                    {
                        "kind": d["kind"],
                        "title": d["title"],
                        "due_date": str(d["due_date"]),
                        "status": d["status"],
                    }
                    for d in deadlines
                ],
            )

    return CommandSummaryOut(
        organization_name=org_name,
        personal=personal,
        company=company,
        company_operations=company_ops,
        personal_overview=personal_ov,
    )


@router.post("/{workspace_id}/activate", response_model=ActiveWorkspaceOut)
async def activate_workspace(
    workspace_id: UUID,
    request: Request,
    response: Response,
    principal: Owner,
) -> ActiveWorkspaceOut:
    await service.ensure_founder_workspaces(principal)
    ctx = await service.resolve_workspace(principal.user_id, workspace_id)
    token_hash = _session_token_hash(request)
    if token_hash is not None:
        await db.execute(
            "UPDATE owner_sessions SET active_tenant_id = $1 WHERE tenant_id = $2 AND token_hash = $3",
            ctx.tenant_id,
            principal.primary_tenant_id,
            token_hash,
        )
    response.set_cookie(
        ACTIVE_WORKSPACE_COOKIE,
        str(ctx.tenant_id),
        path="/",
        max_age=30 * 24 * 3600,
        httponly=True,
        samesite="lax",
        secure=request.app.state.settings.public_api_url.startswith("https://") or request.url.scheme == "https",
    )
    await log_activity(
        ctx.tenant_id,
        actor_type="user",
        actor_id=ctx.user_id,
        action="workspace.activated",
        entity_type="workspace",
        entity_id=ctx.tenant_id,
        details={"kind": ctx.kind, "name": ctx.name},
    )
    return ActiveWorkspaceOut(
        active_workspace_id=ctx.tenant_id,
        kind=ctx.kind,  # type: ignore[arg-type]
        name=ctx.name,
        role_key=ctx.role_key,
    )


@router.get("/{workspace_id}", response_model=WorkspaceDetail)
async def get_workspace_detail(workspace_id: UUID, request: Request, principal: Owner) -> WorkspaceDetail:
    await service.ensure_founder_workspaces(principal)
    ctx = await service.resolve_workspace(principal.user_id, workspace_id)
    service.require_perm(ctx, "workspace:read")
    rows = await service.list_user_workspaces(principal.user_id)
    active_id = await _active_workspace_id(request, principal, rows)
    row = next(r for r in rows if r["id"] == ctx.tenant_id)
    counts = WorkspaceCounts(**(await service.workspace_counts(ctx.tenant_id)))
    return WorkspaceDetail(**_to_summary(row, active_id).model_dump(), counts=counts)


@router.get("/{workspace_id}/members", response_model=list[MemberOut])
async def get_members(workspace_id: UUID, principal: Owner) -> list[MemberOut]:
    await service.ensure_founder_workspaces(principal)
    ctx = await service.resolve_workspace(principal.user_id, workspace_id)
    service.require_perm(ctx, "members:read")
    return [MemberOut(**r) for r in await service.list_members(ctx.tenant_id)]


@router.get("/{workspace_id}/policies", response_model=list[PolicyOut])
async def get_policies(workspace_id: UUID, principal: Owner) -> list[PolicyOut]:
    await service.ensure_founder_workspaces(principal)
    ctx = await service.resolve_workspace(principal.user_id, workspace_id)
    service.require_perm(ctx, "workspace:read")
    return [PolicyOut(**r) for r in await service.list_policies(ctx.tenant_id)]


@router.patch("/{workspace_id}/policies/{policy_id}", response_model=PolicyOut)
async def patch_policy(
    workspace_id: UUID,
    policy_id: UUID,
    body: PolicyPatch,
    principal: Owner,
) -> PolicyOut:
    await service.ensure_founder_workspaces(principal)
    ctx = await service.resolve_workspace(principal.user_id, workspace_id)
    updated = await service.update_policy(
        ctx,
        policy_id,
        autonomy_level=body.autonomy_level,
        requires_human_approval=body.requires_human_approval,
    )
    return PolicyOut(**updated)
