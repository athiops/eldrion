"""Business logic for Eldrion organizations, two-tenant workspaces, RBAC, and policies.

`Personal` and `Eldrion HQ` are stored as separate rows in `tenants` linked to one `organizations`
row so Demarly's existing tenant_id isolation and composite foreign keys apply natively without
duplicating core tables or weakening security boundaries.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any
from uuid import UUID

from demarly import db
from demarly.activity import log_activity
from demarly.auth import Principal
from demarly.errors import Forbidden, NotFound

PERMISSIONS: tuple[tuple[str, str], ...] = (
    ("workspace:read", "Read workspace metadata and summaries"),
    ("workspace:manage", "Update workspace settings"),
    ("members:read", "View workspace members"),
    ("members:manage", "Invite or remove workspace members"),
    ("policies:manage", "Modify autonomy policy settings"),
    ("activity:read", "Read workspace activity feed"),
    ("executives:read", "View AI Executive Office (Phase 3)"),
    ("executives:command", "Issue directives to AI executives (Phase 3)"),
    ("approvals:decide", "Approve or reject founder decisions"),
    ("finance:read", "Read financial records (Phase 5)"),
    ("finance:approve", "Approve financial requests (Phase 5)"),
)

SYSTEM_ROLES: dict[str, tuple[str, str, tuple[str, ...]]] = {
    "founder": ("Founder", "Full authority over the workspace.", tuple(p[0] for p in PERMISSIONS)),
    "admin": (
        "Administrator",
        "Operational administration without ownership transfer.",
        (
            "workspace:read", "workspace:manage", "members:read", "members:manage",
            "policies:manage", "activity:read", "executives:read", "finance:read",
        ),
    ),
    "member": (
        "Member",
        "Standard contributor access.",
        ("workspace:read", "members:read", "executives:read"),
    ),
    "readonly": (
        "Read-only viewer",
        "Read-only visibility into authorized workspace summaries.",
        ("workspace:read",),
    ),
}

DEFAULT_POLICIES: tuple[tuple[str, str, str, str, int, bool, bool], ...] = (
    ("research.advisory", "Research and synthesis", "Advisory analysis and drafts.", "research", 1, False, False),
    ("engineering.review", "Engineering analysis", "Read-only code and PR reviews.", "engineering", 1, True, False),
    ("marketing.drafts", "Marketing drafts", "Internal campaign and brand drafts.", "marketing", 1, True, False),
    ("finance.actions", "Financial actions", "Budgets, expenses, and financial operations.", "finance", 1, True, True),
    ("legal.actions", "Legal decisions", "Contracts, compliance, and binding legal terms.", "legal", 1, True, True),
    ("hiring.actions", "Hiring and employment", "Offers, contracts, and HR decisions.", "hiring", 1, True, True),
    ("external.comms", "External communications", "Messages sent outside Eldrion.", "external_comms", 1, True, True),
    (
        "publishing.public",
        "Public publishing",
        "Public releases, posts, and announcements.",
        "publishing",
        1,
        True,
        True,
    ),
    ("destructive.ops", "Destructive operations", "Deletions or irreversible changes.", "destructive", 4, True, True),
    (
        "security.policy",
        "Security & permission policies",
        "Permission, access-control, and security-policy changes.",
        "security_policy",
        4,
        True,
        True,
    ),
)

DEFAULT_ORG_NAME = "Eldrion"
DEFAULT_ORG_SLUG = "eldrion"
PERSONAL_NAME = "Personal"
PERSONAL_SLUG = "personal"
COMPANY_NAME = "Eldrion HQ"


@dataclass(frozen=True)
class WorkspaceContext:
    user_id: UUID
    tenant_id: UUID
    organization_id: UUID | None
    kind: str
    name: str
    slug: str | None
    role_key: str
    permissions: frozenset[str]


async def _ensure_rbac_catalog() -> dict[str, UUID]:
    perm_ids: dict[str, UUID] = {}
    for key, desc in PERMISSIONS:
        perm_ids[key] = await db.fetchval(
            """
            INSERT INTO workspace_permissions (key, description) VALUES ($1, $2)
            ON CONFLICT (key) DO UPDATE SET description = EXCLUDED.description
            RETURNING id
            """,
            key,
            desc,
        )
    role_ids: dict[str, UUID] = {}
    for rkey, (rname, rdesc, rperms) in SYSTEM_ROLES.items():
        rid = await db.fetchval(
            """
            INSERT INTO workspace_roles (organization_id, key, name, description, is_system)
            VALUES (NULL, $1, $2, $3, true)
            ON CONFLICT (key) WHERE organization_id IS NULL
            DO UPDATE SET name = EXCLUDED.name, description = EXCLUDED.description
            RETURNING id
            """,
            rkey,
            rname,
            rdesc,
        )
        role_ids[rkey] = rid
        for pk in rperms:
            await db.execute(
                """
                INSERT INTO workspace_role_permissions (role_id, permission_id)
                VALUES ($1, $2)
                ON CONFLICT DO NOTHING
                """,
                rid,
                perm_ids[pk],
            )
    return role_ids


async def _seed_default_policies(tenant_id: UUID) -> None:
    for pkey, label, desc, domain, level, req_approval, locked in DEFAULT_POLICIES:
        await db.execute(
            """
            INSERT INTO workspace_policies (
                tenant_id, key, label, description, domain, autonomy_level, requires_human_approval, locked_approval
            )
            VALUES ($1, $2, $3, $4, $5, $6, $7, $8)
            ON CONFLICT (tenant_id, key) DO NOTHING
            """,
            tenant_id,
            pkey,
            label,
            desc,
            domain,
            level,
            req_approval,
            locked,
        )


async def ensure_founder_workspaces(principal: Principal) -> UUID | None:
    """Idempotently attach the founder's existing primary tenant as Eldrion HQ and create Personal.

    Only bootstraps when `principal.user_id` is the actual owner of `principal.tenant_id`.
    Non-owners are never auto-granted `founder` or provisioned an organization.
    """
    async with db.transaction():
        await db.advisory_xact_lock(f"eldrion.workspaces.{principal.user_id}")
        primary = await db.fetchrow(
            "SELECT id, owner_user_id, organization_id, kind, name, slug, timezone FROM tenants WHERE id = $1",
            principal.primary_tenant_id,
        )
        if primary is None:
            raise NotFound("Primary workspace not found.")
        if primary["owner_user_id"] != principal.user_id:
            return primary["organization_id"]
        role_ids = await _ensure_rbac_catalog()

        org_id: UUID | None = primary["organization_id"]
        if org_id is None:
            existing_org = await db.fetchrow(
                "SELECT id FROM organizations WHERE owner_user_id = $1 ORDER BY created_at LIMIT 1",
                principal.user_id,
            )
            if existing_org is not None:
                org_id = existing_org["id"]
            else:
                slug = DEFAULT_ORG_SLUG
                if await db.fetchval("SELECT 1 FROM organizations WHERE slug = $1", slug):
                    slug = f"{DEFAULT_ORG_SLUG}-{str(principal.user_id)[:8]}"
                org_id = await db.fetchval(
                    """
                    INSERT INTO organizations (name, slug, owner_user_id)
                    VALUES ($1, $2, $3)
                    RETURNING id
                    """,
                    DEFAULT_ORG_NAME,
                    slug,
                    principal.user_id,
                )
            await db.execute(
                """
                UPDATE tenants
                SET organization_id = $2,
                    kind = CASE WHEN kind = 'personal' THEN 'personal' ELSE 'company' END
                WHERE id = $1
                """,
                primary["id"],
                org_id,
            )

        # Ensure the founder has a dedicated separate Personal tenant under the same organization.
        personal_id = await db.fetchval(
            """
            SELECT id FROM tenants
            WHERE organization_id = $1 AND owner_user_id = $2 AND kind = 'personal'
            LIMIT 1
            """,
            org_id,
            principal.user_id,
        )
        if personal_id is None:
            p_slug = PERSONAL_SLUG
            if await db.fetchval("SELECT 1 FROM tenants WHERE slug = $1", p_slug):
                p_slug = f"{PERSONAL_SLUG}-{str(principal.user_id)[:8]}"
            personal_id = await db.fetchval(
                """
                INSERT INTO tenants (name, slug, owner_user_id, timezone, organization_id, kind)
                VALUES ($1, $2, $3, $4, $5, 'personal')
                RETURNING id
                """,
                PERSONAL_NAME,
                p_slug,
                principal.user_id,
                primary["timezone"],
                org_id,
            )

        for tenant_id in (primary["id"], personal_id):
            await db.execute(
                """
                INSERT INTO workspace_memberships (tenant_id, user_id, role_id, status)
                VALUES ($1, $2, $3, 'active')
                ON CONFLICT (tenant_id, user_id) DO NOTHING
                """,
                tenant_id,
                principal.user_id,
                role_ids["founder"],
            )
            await _seed_default_policies(tenant_id)

        return org_id


async def list_user_workspaces(user_id: UUID) -> list[dict[str, Any]]:
    rows = await db.fetch(
        """
        SELECT t.id, t.organization_id, COALESCE(o.name, t.name) AS organization_name,
               t.kind, t.name, t.slug, t.timezone, t.owner_user_id,
               r.key AS role_key, r.name AS role_name,
               COALESCE(array_agg(p.key ORDER BY p.key) FILTER (WHERE p.key IS NOT NULL), '{}') AS permissions
        FROM workspace_memberships m
        JOIN tenants t ON t.id = m.tenant_id
        LEFT JOIN organizations o ON o.id = t.organization_id
        JOIN workspace_roles r ON r.id = m.role_id
        LEFT JOIN workspace_role_permissions rp ON rp.role_id = r.id
        LEFT JOIN workspace_permissions p ON p.id = rp.permission_id
        WHERE m.user_id = $1
          AND m.status = 'active'
          AND (t.kind <> 'personal' OR t.owner_user_id = $1)
        GROUP BY t.id, o.name, r.key, r.name
        ORDER BY CASE WHEN t.kind = 'company' THEN 0 ELSE 1 END, t.created_at
        """,
        user_id,
    )
    return [dict(r) for r in rows]


async def resolve_workspace(user_id: UUID, workspace_id: UUID) -> WorkspaceContext:
    row = await db.fetchrow(
        """
        SELECT t.id AS tenant_id, t.organization_id, t.kind, t.name, t.slug, t.owner_user_id,
               r.key AS role_key,
               COALESCE(array_agg(p.key) FILTER (WHERE p.key IS NOT NULL), '{}') AS perms
        FROM tenants t
        JOIN workspace_memberships m
          ON m.tenant_id = t.id AND m.user_id = $2 AND m.status = 'active'
        JOIN workspace_roles r ON r.id = m.role_id
        LEFT JOIN workspace_role_permissions rp ON rp.role_id = r.id
        LEFT JOIN workspace_permissions p ON p.id = rp.permission_id
        WHERE t.id = $1
        GROUP BY t.id, r.key
        """,
        workspace_id,
        user_id,
    )
    if row is None:
        raise Forbidden("You do not have access to this workspace.", code="workspace_forbidden")
    if row["kind"] == "personal" and row["owner_user_id"] != user_id:
        raise Forbidden("Personal workspaces are strictly private.", code="personal_workspace_private")
    return WorkspaceContext(
        user_id=user_id,
        tenant_id=row["tenant_id"],
        organization_id=row["organization_id"],
        kind=row["kind"],
        name=row["name"],
        slug=row["slug"],
        role_key=row["role_key"],
        permissions=frozenset(row["perms"]),
    )


def require_perm(ctx: WorkspaceContext, permission: str) -> None:
    if permission not in ctx.permissions:
        raise Forbidden(f"Missing required permission: {permission}", code="permission_denied")


async def workspace_counts(tenant_id: UUID) -> dict[str, int]:
    """Read counts strictly scoped to a single tenant_id."""
    return {
        "agents": int(await db.fetchval("SELECT count(*) FROM agents WHERE tenant_id = $1", tenant_id)),
        "threads": int(
            await db.fetchval("SELECT count(*) FROM threads WHERE tenant_id = $1 AND archived_at IS NULL", tenant_id)
        ),
        "kb_pages": int(
            await db.fetchval("SELECT count(*) FROM kb_pages WHERE tenant_id = $1 AND archived_at IS NULL", tenant_id)
        ),
        "pending_approvals": int(
            await db.fetchval("SELECT count(*) FROM approvals WHERE tenant_id = $1 AND status = 'pending'", tenant_id)
        ),
        "members": int(
            await db.fetchval(
                "SELECT count(*) FROM workspace_memberships WHERE tenant_id = $1 AND status = 'active'",
                tenant_id,
            )
        ),
        "policies": int(await db.fetchval("SELECT count(*) FROM workspace_policies WHERE tenant_id = $1", tenant_id)),
        "locked_policies": int(
            await db.fetchval(
                "SELECT count(*) FROM workspace_policies WHERE tenant_id = $1 AND locked_approval = true",
                tenant_id,
            )
        ),
        "active_projects": int(
            await db.fetchval(
                "SELECT count(*) FROM work_projects WHERE tenant_id = $1 AND status = 'active'",
                tenant_id,
            )
        ),
        "open_tasks": int(
            await db.fetchval(
                "SELECT count(*) FROM work_tasks WHERE tenant_id = $1 AND status NOT IN ('done', 'cancelled')",
                tenant_id,
            )
        ),
    }


async def list_members(tenant_id: UUID) -> list[dict[str, Any]]:
    rows = await db.fetch(
        """
        SELECT m.id, u.id AS user_id, u.email, u.name,
               r.key AS role_key, r.name AS role_name, m.status, m.created_at
        FROM workspace_memberships m
        JOIN users u ON u.id = m.user_id
        JOIN workspace_roles r ON r.id = m.role_id
        WHERE m.tenant_id = $1
        ORDER BY m.created_at
        """,
        tenant_id,
    )
    return [dict(r) for r in rows]


async def list_policies(tenant_id: UUID) -> list[dict[str, Any]]:
    rows = await db.fetch(
        """
        SELECT id, key, label, description, domain, autonomy_level,
               requires_human_approval, locked_approval, updated_at
        FROM workspace_policies
        WHERE tenant_id = $1
        ORDER BY locked_approval DESC, domain, key
        """,
        tenant_id,
    )
    return [dict(r) for r in rows]


async def update_policy(
    ctx: WorkspaceContext,
    policy_id: UUID,
    *,
    autonomy_level: int,
    requires_human_approval: bool,
) -> dict[str, Any]:
    require_perm(ctx, "policies:manage")
    existing = await db.fetchrow(
        "SELECT id, key, locked_approval FROM workspace_policies WHERE tenant_id = $1 AND id = $2",
        ctx.tenant_id,
        policy_id,
    )
    if existing is None:
        raise NotFound("Policy not found in this workspace.")
    if existing["locked_approval"] and not requires_human_approval:
        await log_activity(
            ctx.tenant_id,
            actor_type="user",
            actor_id=ctx.user_id,
            action="workspace.policy.lock_denied",
            entity_type="policy",
            entity_id=policy_id,
            details={"key": existing["key"], "requested_autonomy": autonomy_level},
        )
        raise Forbidden(
            "Founder approval cannot be disabled for sensitive governance domains.",
            code="approval_lock_enforced",
        )
    row = await db.fetchrow(
        """
        UPDATE workspace_policies
        SET autonomy_level = $3, requires_human_approval = $4
        WHERE tenant_id = $1 AND id = $2
        RETURNING id, key, label, description, domain, autonomy_level,
                  requires_human_approval, locked_approval, updated_at
        """,
        ctx.tenant_id,
        policy_id,
        autonomy_level,
        requires_human_approval,
    )
    await log_activity(
        ctx.tenant_id,
        actor_type="user",
        actor_id=ctx.user_id,
        action="workspace.policy.updated",
        entity_type="policy",
        entity_id=policy_id,
        details={
            "key": row["key"],
            "autonomy_level": row["autonomy_level"],
            "requires_human_approval": row["requires_human_approval"],
        },
    )
    return dict(row)
