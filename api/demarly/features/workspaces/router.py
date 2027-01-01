"""REST routes for Eldrion multi-workspace management, Command summary, and governance policies."""

from __future__ import annotations

import hashlib
import re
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
    org_name = service.DEFAULT_ORG_NAME

    for row in rows:
        if "workspace:read" not in row["permissions"]:
            continue
        org_name = row["organization_name"]
        counts = WorkspaceCounts(**(await service.workspace_counts(row["id"])))
        card = CommandWorkspaceCard(
            workspace_id=row["id"],
            name=row["name"],
            slug=row["slug"],
            kind=row["kind"],
            role_key=row["role_key"],
            counts=counts,
        )
        if row["kind"] == "personal":
            personal = card
        elif row["kind"] == "company":
            company = card

    return CommandSummaryOut(organization_name=org_name, personal=personal, company=company)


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
