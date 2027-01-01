"""Core business logic for Eldrion Phase 3: AI Executive Office, Departments, OKRs,
Bounded DAG Coordination Engine, Founder Decision Center, and Executive Briefings.

Reuses Demarly's existing `agents`, `handoffs.service.create_handoff`, `approvals`,
`intelligence.service.assemble_context`, `activity.log_activity`, and `workspace_policies`.
"""

from __future__ import annotations

from datetime import date
from typing import Any
from uuid import UUID, uuid4

from asyncpg import CheckViolationError, ForeignKeyViolationError

from demarly import db
from demarly.activity import log_activity
from demarly.errors import BadRequest, Conflict, Forbidden, NotFound
from demarly.features.handoffs import service as handoffs_service
from demarly.features.intelligence import service as intel_service
from demarly.features.orchestrator import settings as orch_settings
from demarly.ids import new_public_id

from .catalog import EXECUTIVE_BLUEPRINTS, SENSITIVE_CATEGORIES


async def _require_company_tenant(tenant_id: UUID) -> dict[str, Any]:
    row = await db.fetchrow(
        "SELECT id, kind, name, owner_user_id FROM tenants WHERE id = $1",
        tenant_id,
    )
    if row is None:
        raise NotFound("Workspace not found.")
    if row["kind"] != "company":
        raise Forbidden(
            "AI Executive Office is restricted to company workspaces (Eldrion HQ).",
            code="company_workspace_required",
        )
    return dict(row)


async def ensure_executive_office(tenant_id: UUID, user_id: UUID | None = None) -> None:
    """Idempotently seed the 9 AI executive roles, initial revisions, and 9 departments."""
    await _require_company_tenant(tenant_id)
    async with db.transaction():
        await db.advisory_xact_lock(f"eldrion.exec_office.{tenant_id}")
        exec_ids: dict[str, UUID] = {}

        # Pass 1: create/fetch all 9 executive rows
        for bp in EXECUTIVE_BLUEPRINTS:
            eid = await db.fetchval(
                """
                INSERT INTO exec_executives (tenant_id, role_key, title, display_name)
                VALUES ($1, $2, $3, $4)
                ON CONFLICT (tenant_id, role_key) DO UPDATE SET title = EXCLUDED.title
                RETURNING id
                """,
                tenant_id,
                bp["role_key"],
                bp["title"],
                bp["display_name"],
            )
            exec_ids[bp["role_key"]] = eid

        # Pass 2: link reporting hierarchy + create v1 revision if none + create department
        for bp in EXECUTIVE_BLUEPRINTS:
            eid = exec_ids[bp["role_key"]]
            parent_id = exec_ids[bp["reports_to"]] if bp["reports_to"] else None
            await db.execute(
                "UPDATE exec_executives SET reports_to_executive_id = $3 WHERE tenant_id = $1 AND id = $2",
                tenant_id,
                eid,
                parent_id,
            )
            has_rev = await db.fetchval(
                "SELECT active_revision_id FROM exec_executives WHERE tenant_id = $1 AND id = $2",
                tenant_id,
                eid,
            )
            if has_rev is None:
                rev_id = await db.fetchval(
                    """
                    INSERT INTO exec_revisions (
                        tenant_id, executive_id, version, mandate, responsibilities,
                        domain_boundaries, context_requirements, reporting_obligations,
                        escalation_conditions, policy_domain, can_delegate_to, created_by
                    )
                    VALUES ($1, $2, 1, $3, $4, $5, $6, $7, $8, $9, $10, $11)
                    ON CONFLICT (tenant_id, executive_id, version) DO UPDATE SET mandate = EXCLUDED.mandate
                    RETURNING id
                    """,
                    tenant_id,
                    eid,
                    bp["mandate"],
                    bp["responsibilities"],
                    bp["domain_boundaries"],
                    bp["context_requirements"],
                    bp["reporting_obligations"],
                    bp["escalation_conditions"],
                    bp["policy_domain"],
                    bp["can_delegate_to"],
                    user_id,
                )
                await db.execute(
                    "UPDATE exec_executives SET active_revision_id = $3 WHERE tenant_id = $1 AND id = $2",
                    tenant_id,
                    eid,
                    rev_id,
                )
            await db.execute(
                """
                INSERT INTO dept_departments (tenant_id, slug, name, description, owner_executive_id)
                VALUES ($1, $2, $3, $4, $5)
                ON CONFLICT (tenant_id, slug) DO NOTHING
                """,
                tenant_id,
                bp["dept_slug"],
                bp["dept_name"],
                bp["dept_description"],
                eid,
            )


# ---------------------------------------------------------------------------------------------
# Executives & Zero-Downtime Revision Swapping
# ---------------------------------------------------------------------------------------------


async def list_executives(tenant_id: UUID, user_id: UUID | None = None) -> list[dict[str, Any]]:
    await ensure_executive_office(tenant_id, user_id)
    rows = await db.fetch(
        """
        SELECT e.id, e.role_key, e.title, e.display_name, e.reports_to_executive_id, e.status,
               d.id AS department_id, d.name AS department_name,
               r.id AS rev_id, r.version, r.mandate, r.responsibilities, r.domain_boundaries,
               r.context_requirements, r.reporting_obligations, r.escalation_conditions,
               r.conflict_policy, r.policy_domain, r.can_delegate_to, r.bound_agent_id,
               r.provider_kind, r.model_name, r.model_profile_ref, r.autonomy_level, r.change_note,
               r.restored_from_revision_id, r.created_by, r.created_at AS rev_created_at
        FROM exec_executives e
        LEFT JOIN dept_departments d ON d.tenant_id = e.tenant_id AND d.owner_executive_id = e.id
        LEFT JOIN exec_revisions r ON r.tenant_id = e.tenant_id AND r.id = e.active_revision_id
        WHERE e.tenant_id = $1
        ORDER BY (e.role_key = 'ceo') DESC, e.role_key
        """,
        tenant_id,
    )
    out = []
    for row in rows:
        rev = None
        if row["rev_id"] is not None:
            rev = {
                "id": row["rev_id"],
                "version": row["version"],
                "mandate": row["mandate"],
                "responsibilities": list(row["responsibilities"]),
                "domain_boundaries": list(row["domain_boundaries"]),
                "context_requirements": list(row["context_requirements"]),
                "reporting_obligations": list(row["reporting_obligations"]),
                "escalation_conditions": list(row["escalation_conditions"]),
                "conflict_policy": row["conflict_policy"],
                "policy_domain": row["policy_domain"],
                "can_delegate_to": list(row["can_delegate_to"]),
                "bound_agent_id": row["bound_agent_id"],
                "provider_kind": row["provider_kind"],
                "model_name": row["model_name"],
                "model_profile_ref": row["model_profile_ref"],
                "autonomy_level": row["autonomy_level"],
                "change_note": row["change_note"],
                "restored_from_revision_id": row["restored_from_revision_id"],
                "created_by": row["created_by"],
                "created_at": row["rev_created_at"],
            }
        out.append(
            {
                "id": row["id"],
                "role_key": row["role_key"],
                "title": row["title"],
                "display_name": row["display_name"],
                "reports_to_executive_id": row["reports_to_executive_id"],
                "status": row["status"],
                "active_revision": rev,
                "department_id": row["department_id"],
                "department_name": row["department_name"],
            }
        )
    return out


async def get_provider_status(tenant_id: UUID) -> dict[str, Any]:
    """Inspect Demarly's existing encrypted workspace LLM configuration without exposing keys."""
    await _require_company_tenant(tenant_id)
    config, source = await orch_settings.load(tenant_id)
    return {
        "configured": bool(config.base_url and config.model),
        "source": source,
        "mode": config.mode,
        "base_url": config.base_url,
        "default_model": config.model,
        "has_api_key": bool(config.api_key),
    }


async def list_revisions(tenant_id: UUID, executive_id: UUID) -> list[dict[str, Any]]:
    await _require_company_tenant(tenant_id)
    exists = await db.fetchval(
        "SELECT id FROM exec_executives WHERE tenant_id = $1 AND id = $2",
        tenant_id,
        executive_id,
    )
    if exists is None:
        raise NotFound("Executive not found in this workspace.")
    rows = await db.fetch(
        """
        SELECT r.*, (e.active_revision_id = r.id) AS is_active, u.name AS created_by_name
        FROM exec_revisions r
        JOIN exec_executives e ON e.tenant_id = r.tenant_id AND e.id = r.executive_id
        LEFT JOIN users u ON u.id = r.created_by
        WHERE r.tenant_id = $1 AND r.executive_id = $2
        ORDER BY r.version DESC
        """,
        tenant_id,
        executive_id,
    )
    return [dict(r) for r in rows]


async def create_revision(
    tenant_id: UUID,
    user_id: UUID,
    executive_id: UUID,
    *,
    mandate: str | None = None,
    bound_agent_id: UUID | None = None,
    provider_kind: str | None = None,
    model_name: str | None = None,
    model_profile_ref: str | None = None,
    autonomy_level: int | None = None,
    can_delegate_to: list[str] | None = None,
    change_note: str = "",
) -> dict[str, Any]:
    """Swap an executive's model, provider, bound Demarly agent, or mandate without altering policies."""
    await ensure_executive_office(tenant_id, user_id)
    if provider_kind == "openai_compatible" and model_name is not None and not model_name.strip():
        raise BadRequest("model_name cannot be empty for openai_compatible provider.")
    async with db.transaction():
        ex = await db.fetchrow(
            "SELECT id, role_key, active_revision_id FROM exec_executives WHERE tenant_id = $1 AND id = $2",
            tenant_id,
            executive_id,
        )
        if ex is None:
            raise NotFound("Executive not found in this workspace.")
        prev = await db.fetchrow(
            "SELECT * FROM exec_revisions WHERE tenant_id = $1 AND id = $2",
            tenant_id,
            ex["active_revision_id"],
        )
        next_ver = int(
            await db.fetchval(
                "SELECT COALESCE(MAX(version), 0) + 1 FROM exec_revisions WHERE tenant_id = $1 AND executive_id = $2",
                tenant_id,
                executive_id,
            )
        )
        eff_model_name = model_name.strip() if model_name is not None else prev["model_name"]
        eff_profile = (
            model_profile_ref
            if model_profile_ref is not None
            else (eff_model_name or prev["model_profile_ref"])
        )
        eff_autonomy = autonomy_level if autonomy_level is not None else prev["autonomy_level"]
        if prev["policy_domain"] in SENSITIVE_CATEGORIES and eff_autonomy not in (0, 1, 4):
            # Sensitive-domain executives may observe (0), analyze (1), or escalate at Level 4 — never 2/3.
            raise Forbidden(
                f"Sensitive domain '{prev['policy_domain']}' cannot be elevated to autonomous execution Level "
                f"{eff_autonomy}. Allowed: 0, 1, or 4 (founder approval required).",
                code="sensitive_autonomy_locked",
            )
        try:
            rev = await db.fetchrow(
                """
                INSERT INTO exec_revisions (
                    tenant_id, executive_id, version, mandate, responsibilities, domain_boundaries,
                    context_requirements, reporting_obligations, escalation_conditions,
                    conflict_policy, policy_domain, can_delegate_to, bound_agent_id,
                    provider_kind, model_name, model_profile_ref, autonomy_level, change_note, created_by
                )
                VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10, $11, $12, $13, $14, $15, $16, $17, $18, $19)
                RETURNING *
                """,
                tenant_id,
                executive_id,
                next_ver,
                mandate if mandate is not None else prev["mandate"],
                prev["responsibilities"],
                prev["domain_boundaries"],
                prev["context_requirements"],
                prev["reporting_obligations"],
                prev["escalation_conditions"],
                prev["conflict_policy"],
                prev["policy_domain"],
                can_delegate_to if can_delegate_to is not None else prev["can_delegate_to"],
                bound_agent_id if bound_agent_id is not None else prev["bound_agent_id"],
                provider_kind if provider_kind is not None else prev["provider_kind"],
                eff_model_name,
                eff_profile,
                eff_autonomy,
                change_note.strip(),
                user_id,
            )
        except ForeignKeyViolationError as exc:
            raise BadRequest("Bound agent does not exist in this workspace.") from exc
        await db.execute(
            "UPDATE exec_executives SET active_revision_id = $3 WHERE tenant_id = $1 AND id = $2",
            tenant_id,
            executive_id,
            rev["id"],
        )
    await log_activity(
        tenant_id,
        actor_type="user",
        actor_id=user_id,
        action="exec.revision.created",
        entity_type="executive",
        entity_id=executive_id,
        details={
            "role_key": ex["role_key"],
            "version": next_ver,
            "provider_kind": rev["provider_kind"],
            "model_name": rev["model_name"],
            "model_profile_ref": rev["model_profile_ref"],
        },
    )
    return dict(rev)


async def activate_revision(
    tenant_id: UUID,
    user_id: UUID,
    executive_id: UUID,
    revision_id: UUID,
    *,
    change_note: str = "Activated historical revision",
) -> dict[str, Any]:
    """Roll back / activate a historical revision safely by recording an immutable rollback revision."""
    tenant = await _require_company_tenant(tenant_id)
    if tenant["owner_user_id"] != user_id:
        raise Forbidden("Only the founder may activate or roll back executive revisions.")
    async with db.transaction():
        ex = await db.fetchrow(
            "SELECT id, role_key FROM exec_executives WHERE tenant_id = $1 AND id = $2",
            tenant_id,
            executive_id,
        )
        if ex is None:
            raise NotFound("Executive not found in this workspace.")
        target = await db.fetchrow(
            "SELECT * FROM exec_revisions WHERE tenant_id = $1 AND executive_id = $2 AND id = $3",
            tenant_id,
            executive_id,
            revision_id,
        )
        if target is None:
            raise NotFound("Revision not found for this executive.")
        next_ver = int(
            await db.fetchval(
                "SELECT COALESCE(MAX(version), 0) + 1 FROM exec_revisions WHERE tenant_id = $1 AND executive_id = $2",
                tenant_id,
                executive_id,
            )
        )
        new_rev = await db.fetchrow(
            """
            INSERT INTO exec_revisions (
                tenant_id, executive_id, version, mandate, responsibilities, domain_boundaries,
                context_requirements, reporting_obligations, escalation_conditions,
                conflict_policy, policy_domain, can_delegate_to, bound_agent_id,
                provider_kind, model_name, model_profile_ref, autonomy_level, change_note,
                restored_from_revision_id, created_by
            )
            VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10, $11, $12, $13, $14, $15, $16, $17, $18, $19, $20)
            RETURNING *
            """,
            tenant_id,
            executive_id,
            next_ver,
            target["mandate"],
            target["responsibilities"],
            target["domain_boundaries"],
            target["context_requirements"],
            target["reporting_obligations"],
            target["escalation_conditions"],
            target["conflict_policy"],
            target["policy_domain"],
            target["can_delegate_to"],
            target["bound_agent_id"],
            target["provider_kind"],
            target["model_name"],
            target["model_profile_ref"],
            target["autonomy_level"],
            change_note.strip() or f"Rolled back to v{target['version']}",
            target["id"],
            user_id,
        )
        await db.execute(
            "UPDATE exec_executives SET active_revision_id = $3 WHERE tenant_id = $1 AND id = $2",
            tenant_id,
            executive_id,
            new_rev["id"],
        )
    await log_activity(
        tenant_id,
        actor_type="user",
        actor_id=user_id,
        action="exec.revision.rollback",
        entity_type="executive",
        entity_id=executive_id,
        details={
            "role_key": ex["role_key"],
            "restored_from_version": target["version"],
            "new_version": next_ver,
        },
    )
    return dict(new_rev)


# ---------------------------------------------------------------------------------------------
# Departments, Agent Assignments & Evidence-Based OKRs
# ---------------------------------------------------------------------------------------------


async def list_departments(tenant_id: UUID, user_id: UUID | None = None) -> list[dict[str, Any]]:
    await ensure_executive_office(tenant_id, user_id)
    rows = await db.fetch(
        """
        SELECT d.id, d.slug, d.name, d.description, d.owner_executive_id, d.status,
               e.role_key AS owner_role_key, e.display_name AS owner_display_name,
               (SELECT count(*) FROM dept_agent_assignments a
                WHERE a.tenant_id = d.tenant_id AND a.department_id = d.id AND a.status = 'active')::int
                    AS assigned_agents,
               (SELECT count(*) FROM dept_objectives o
                WHERE o.tenant_id = d.tenant_id AND o.department_id = d.id AND o.status = 'active')::int
                    AS active_objectives,
               (SELECT count(*) FROM exec_decisions dec
                WHERE dec.tenant_id = d.tenant_id AND dec.department_id = d.id AND dec.status = 'pending')::int
                    AS pending_decisions
        FROM dept_departments d
        LEFT JOIN exec_executives e ON e.tenant_id = d.tenant_id AND e.id = d.owner_executive_id
        WHERE d.tenant_id = $1
        ORDER BY d.name
        """,
        tenant_id,
    )
    return [dict(r) for r in rows]


async def assign_agent_to_department(
    tenant_id: UUID,
    user_id: UUID,
    department_id: UUID,
    *,
    agent_id: UUID,
    role_label: str,
    allowed_scopes: list[str],
) -> dict[str, Any]:
    await _require_company_tenant(tenant_id)
    try:
        await db.execute(
            """
            INSERT INTO dept_agent_assignments (
                tenant_id, department_id, agent_id, role_label, allowed_scopes, status
            )
            VALUES ($1, $2, $3, $4, $5, 'active')
            ON CONFLICT (tenant_id, department_id, agent_id)
            DO UPDATE SET role_label = EXCLUDED.role_label,
                          allowed_scopes = EXCLUDED.allowed_scopes,
                          status = 'active'
            """,
            tenant_id,
            department_id,
            agent_id,
            role_label,
            allowed_scopes,
        )
    except ForeignKeyViolationError as exc:
        raise BadRequest("Department or agent does not exist in this workspace.") from exc
    await log_activity(
        tenant_id,
        actor_type="user",
        actor_id=user_id,
        action="dept.agent.assigned",
        entity_type="department",
        entity_id=department_id,
        details={"agent_id": str(agent_id), "role_label": role_label},
    )
    row = await db.fetchrow(
        """
        SELECT a.department_id, a.agent_id, ag.name AS agent_name, ag.status AS agent_status,
               a.role_label, a.allowed_scopes, a.status
        FROM dept_agent_assignments a
        JOIN agents ag ON ag.tenant_id = a.tenant_id AND ag.id = a.agent_id
        WHERE a.tenant_id = $1 AND a.department_id = $2 AND a.agent_id = $3
        """,
        tenant_id,
        department_id,
        agent_id,
    )
    return dict(row)


async def list_department_agents(tenant_id: UUID, department_id: UUID) -> list[dict[str, Any]]:
    await _require_company_tenant(tenant_id)
    rows = await db.fetch(
        """
        SELECT a.department_id, a.agent_id, ag.name AS agent_name, ag.status AS agent_status,
               a.role_label, a.allowed_scopes, a.status
        FROM dept_agent_assignments a
        JOIN agents ag ON ag.tenant_id = a.tenant_id AND ag.id = a.agent_id
        WHERE a.tenant_id = $1 AND a.department_id = $2 AND a.status = 'active'
        ORDER BY ag.name
        """,
        tenant_id,
        department_id,
    )
    return [dict(r) for r in rows]


async def revoke_agent_from_department(
    tenant_id: UUID,
    user_id: UUID,
    department_id: UUID,
    agent_id: UUID,
) -> None:
    await _require_company_tenant(tenant_id)
    count = await db.execute_count(
        """
        UPDATE dept_agent_assignments SET status = 'revoked'
        WHERE tenant_id = $1 AND department_id = $2 AND agent_id = $3 AND status = 'active'
        """,
        tenant_id,
        department_id,
        agent_id,
    )
    if count == 0:
        raise NotFound("Active department agent assignment not found.")
    await log_activity(
        tenant_id,
        actor_type="user",
        actor_id=user_id,
        action="dept.agent.revoked",
        entity_type="department",
        entity_id=department_id,
        details={"agent_id": str(agent_id)},
    )


async def update_department(
    tenant_id: UUID,
    user_id: UUID,
    department_id: UUID,
    patch: dict[str, Any],
) -> dict[str, Any]:
    await _require_company_tenant(tenant_id)
    sets, args = [], [tenant_id, department_id]
    for col in ("name", "description", "owner_executive_id", "status"):
        if col in patch and patch[col] is not None:
            args.append(patch[col])
            sets.append(f"{col} = ${len(args)}")
    if not sets:
        row = await db.fetchrow(
            "SELECT * FROM dept_departments WHERE tenant_id = $1 AND id = $2",
            tenant_id,
            department_id,
        )
    else:
        try:
            row = await db.fetchrow(
                f"UPDATE dept_departments SET {', '.join(sets)} WHERE tenant_id = $1 AND id = $2 RETURNING *",
                *args,
            )
        except ForeignKeyViolationError as exc:
            raise BadRequest("Owner executive does not exist in this workspace.") from exc
    if row is None:
        raise NotFound("Department not found.")
    await log_activity(
        tenant_id,
        actor_type="user",
        actor_id=user_id,
        action="dept.updated",
        entity_type="department",
        entity_id=department_id,
        details={"fields": sorted(patch.keys())},
    )
    return dict(row)


async def _record_okr_history(
    tenant_id: UUID,
    *,
    entity_type: str,
    entity_id: UUID,
    previous_value: Any = None,
    new_value: Any = None,
    previous_status: str | None = None,
    new_status: str | None = None,
    evidence_ref: str = "",
    note: str = "",
    changed_by: UUID | None = None,
) -> None:
    await db.execute(
        """
        INSERT INTO dept_okr_history (
            tenant_id, entity_type, entity_id, previous_value, new_value,
            previous_status, new_status, evidence_ref, note, changed_by
        )
        VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10)
        """,
        tenant_id,
        entity_type,
        entity_id,
        previous_value,
        new_value,
        previous_status,
        new_status,
        evidence_ref[:500],
        note[:500],
        changed_by,
    )


async def list_okr_history(tenant_id: UUID, entity_type: str, entity_id: UUID) -> list[dict[str, Any]]:
    await _require_company_tenant(tenant_id)
    rows = await db.fetch(
        """
        SELECT h.*, u.name AS changed_by_name
        FROM dept_okr_history h
        LEFT JOIN users u ON u.id = h.changed_by
        WHERE h.tenant_id = $1 AND h.entity_type = $2 AND h.entity_id = $3
        ORDER BY h.created_at DESC
        LIMIT 50
        """,
        tenant_id,
        entity_type,
        entity_id,
    )
    return [dict(r) for r in rows]


async def create_objective(tenant_id: UUID, user_id: UUID, data: dict[str, Any]) -> dict[str, Any]:
    await ensure_executive_office(tenant_id, user_id)
    dept_exec = await db.fetchval(
        "SELECT owner_executive_id FROM dept_departments WHERE tenant_id = $1 AND id = $2",
        tenant_id,
        data["department_id"],
    )
    if dept_exec is None:
        raise NotFound("Department not found in this workspace.")
    owner_exec = data.get("owner_executive_id") or dept_exec
    try:
        row = await db.fetchrow(
            """
            INSERT INTO dept_objectives (
                tenant_id, department_id, owner_executive_id, linked_project_id,
                linked_milestone_id, due_date, title, description, review_period,
                risks, blockers, dependencies_note
            )
            VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10, $11, $12)
            RETURNING *
            """,
            tenant_id,
            data["department_id"],
            owner_exec,
            data.get("linked_project_id"),
            data.get("linked_milestone_id"),
            data.get("due_date"),
            data["title"].strip(),
            data["description"],
            data["review_period"],
            data["risks"],
            data["blockers"],
            data["dependencies_note"],
        )
    except ForeignKeyViolationError as exc:
        raise BadRequest("Referenced project, milestone, or executive does not exist in this workspace.") from exc
    await _record_okr_history(
        tenant_id,
        entity_type="objective",
        entity_id=row["id"],
        new_status=row["status"],
        note="Objective created",
        changed_by=user_id,
    )
    return dict(row)


async def list_objectives(
    tenant_id: UUID,
    department_id: UUID | None = None,
    *,
    include_archived: bool = False,
) -> list[dict[str, Any]]:
    await _require_company_tenant(tenant_id)
    today = date.today()
    objs = await db.fetch(
        """
        SELECT o.*, d.name AS department_name, e.display_name AS owner_display_name,
               p.title AS linked_project_title, m.title AS linked_milestone_title
        FROM dept_objectives o
        JOIN dept_departments d ON d.tenant_id = o.tenant_id AND d.id = o.department_id
        LEFT JOIN exec_executives e ON e.tenant_id = o.tenant_id AND e.id = o.owner_executive_id
        LEFT JOIN work_projects p ON p.tenant_id = o.tenant_id AND p.id = o.linked_project_id
        LEFT JOIN work_milestones m ON m.tenant_id = o.tenant_id AND m.id = o.linked_milestone_id
        WHERE o.tenant_id = $1
          AND ($2::uuid IS NULL OR o.department_id = $2)
          AND ($3::boolean OR o.archived_at IS NULL)
        ORDER BY o.archived_at NULLS FIRST, o.created_at DESC
        """,
        tenant_id,
        department_id,
        include_archived,
    )
    result = []
    for o in objs:
        krs = await db.fetch(
            """
            SELECT k.*, t.title AS linked_task_title
            FROM dept_key_results k
            LEFT JOIN work_tasks t ON t.tenant_id = k.tenant_id AND t.id = k.linked_task_id
            WHERE k.tenant_id = $1 AND k.objective_id = $2
              AND ($3::boolean OR k.archived_at IS NULL)
            ORDER BY k.created_at
            """,
            tenant_id,
            o["id"],
            include_archived,
        )
        kr_list = []
        pcts = []
        for k in krs:
            base = float(k["baseline_value"])
            cur = float(k["current_value"])
            tgt = float(k["target_value"])
            pct = 100.0 if tgt == base and cur >= tgt else (
                max(0.0, min(100.0, ((cur - base) / (tgt - base)) * 100.0)) if tgt != base else 0.0
            )
            pcts.append(pct)
            kr_overdue = bool(
                k["due_date"] and k["due_date"] < today and k["status"] not in ("achieved", "missed")
            )
            kr_list.append({**dict(k), "progress_pct": round(pct, 1), "is_overdue": kr_overdue})
        obj_overdue = bool(
            o["due_date"] and o["due_date"] < today and o["status"] not in ("achieved", "missed")
        )
        avg_pct = round(sum(pcts) / len(pcts), 1) if pcts else 0.0
        result.append(
            {
                **dict(o),
                "is_overdue": obj_overdue,
                "progress_pct": avg_pct,
                "key_results": kr_list,
            }
        )
    return result


async def update_objective(
    tenant_id: UUID,
    objective_id: UUID,
    patch: dict[str, Any],
    *,
    user_id: UUID | None = None,
) -> dict[str, Any]:
    await _require_company_tenant(tenant_id)
    prev = await db.fetchrow(
        "SELECT * FROM dept_objectives WHERE tenant_id = $1 AND id = $2",
        tenant_id,
        objective_id,
    )
    if prev is None:
        raise NotFound("Objective not found.")
    note = str(patch.pop("note", "") or "")
    allowed = (
        "title", "description", "review_period", "owner_executive_id", "linked_project_id",
        "linked_milestone_id", "due_date", "status", "risks", "blockers",
        "dependencies_note", "evidence_summary",
    )
    sets, args = [], [tenant_id, objective_id]
    for col in allowed:
        if col in patch:
            args.append(patch[col])
            sets.append(f"{col} = ${len(args)}")
    if not sets:
        return dict(prev)
    try:
        row = await db.fetchrow(
            f"UPDATE dept_objectives SET {', '.join(sets)} WHERE tenant_id = $1 AND id = $2 RETURNING *",
            *args,
        )
    except CheckViolationError as exc:
        raise BadRequest("Objectives cannot be marked achieved without non-empty evidence_summary.") from exc
    except ForeignKeyViolationError as exc:
        raise BadRequest("Referenced project, milestone, or executive does not exist.") from exc
    await _record_okr_history(
        tenant_id,
        entity_type="objective",
        entity_id=objective_id,
        previous_status=prev["status"],
        new_status=row["status"],
        evidence_ref=row["evidence_summary"],
        note=note or "Objective updated",
        changed_by=user_id,
    )
    return dict(row)


async def archive_objective(tenant_id: UUID, user_id: UUID, objective_id: UUID) -> dict[str, Any]:
    await _require_company_tenant(tenant_id)
    row = await db.fetchrow(
        """
        UPDATE dept_objectives SET archived_at = COALESCE(archived_at, now())
        WHERE tenant_id = $1 AND id = $2
        RETURNING *
        """,
        tenant_id,
        objective_id,
    )
    if row is None:
        raise NotFound("Objective not found.")
    await _record_okr_history(
        tenant_id,
        entity_type="objective",
        entity_id=objective_id,
        previous_status=row["status"],
        new_status=row["status"],
        note="Objective archived",
        changed_by=user_id,
    )
    return dict(row)


async def create_key_result(
    tenant_id: UUID,
    objective_id: UUID,
    data: dict[str, Any],
    *,
    user_id: UUID | None = None,
) -> dict[str, Any]:
    await _require_company_tenant(tenant_id)
    try:
        row = await db.fetchrow(
            """
            INSERT INTO dept_key_results (
                tenant_id, objective_id, linked_task_id, title, metric_unit,
                baseline_value, current_value, target_value, due_date, notes, evidence_ref
            )
            VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10, $11)
            RETURNING *
            """,
            tenant_id,
            objective_id,
            data.get("linked_task_id"),
            data["title"].strip(),
            data["metric_unit"],
            data["baseline_value"],
            data["current_value"],
            data["target_value"],
            data.get("due_date"),
            data.get("notes", ""),
            data["evidence_ref"],
        )
    except ForeignKeyViolationError as exc:
        raise BadRequest("Referenced objective or task does not exist in this workspace.") from exc
    await _record_okr_history(
        tenant_id,
        entity_type="key_result",
        entity_id=row["id"],
        new_value=row["current_value"],
        new_status=row["status"],
        evidence_ref=row["evidence_ref"],
        note="Key result created",
        changed_by=user_id,
    )
    return dict(row)


async def update_key_result(
    tenant_id: UUID,
    kr_id: UUID,
    patch: dict[str, Any],
    *,
    user_id: UUID | None = None,
) -> dict[str, Any]:
    await _require_company_tenant(tenant_id)
    prev = await db.fetchrow(
        "SELECT * FROM dept_key_results WHERE tenant_id = $1 AND id = $2",
        tenant_id,
        kr_id,
    )
    if prev is None:
        raise NotFound("Key result not found.")
    note = str(patch.pop("note", "") or "")
    sets, args = [], [tenant_id, kr_id]
    for col in ("title", "metric_unit", "target_value", "current_value", "linked_task_id",
                "due_date", "notes", "status", "evidence_ref"):
        if col in patch:
            args.append(patch[col])
            sets.append(f"{col} = ${len(args)}")
    if not sets:
        return dict(prev)
    try:
        row = await db.fetchrow(
            f"UPDATE dept_key_results SET {', '.join(sets)} WHERE tenant_id = $1 AND id = $2 RETURNING *",
            *args,
        )
    except CheckViolationError as exc:
        raise BadRequest("Key results cannot be marked achieved without evidence_ref.") from exc
    except ForeignKeyViolationError as exc:
        raise BadRequest("Referenced task does not exist in this workspace.") from exc
    await _record_okr_history(
        tenant_id,
        entity_type="key_result",
        entity_id=kr_id,
        previous_value=prev["current_value"],
        new_value=row["current_value"],
        previous_status=prev["status"],
        new_status=row["status"],
        evidence_ref=row["evidence_ref"],
        note=note or "Key result updated",
        changed_by=user_id,
    )
    return dict(row)


async def archive_key_result(tenant_id: UUID, user_id: UUID, kr_id: UUID) -> dict[str, Any]:
    await _require_company_tenant(tenant_id)
    row = await db.fetchrow(
        """
        UPDATE dept_key_results SET archived_at = COALESCE(archived_at, now())
        WHERE tenant_id = $1 AND id = $2
        RETURNING *
        """,
        tenant_id,
        kr_id,
    )
    if row is None:
        raise NotFound("Key result not found.")
    await _record_okr_history(
        tenant_id,
        entity_type="key_result",
        entity_id=kr_id,
        previous_value=row["current_value"],
        new_value=row["current_value"],
        previous_status=row["status"],
        new_status=row["status"],
        note="Key result archived",
        changed_by=user_id,
    )
    return dict(row)


# ---------------------------------------------------------------------------------------------
# Bounded DAG Coordination Engine (anti-cycle, depth/step caps, disagreement detection, retries)
# ---------------------------------------------------------------------------------------------


async def create_coordination_run(tenant_id: UUID, user_id: UUID, data: dict[str, Any]) -> dict[str, Any]:
    await ensure_executive_office(tenant_id, user_id)
    idemp_key = data.get("idempotency_key")
    if idemp_key:
        existing = await db.fetchrow(
            "SELECT * FROM exec_coordination_runs WHERE tenant_id = $1 AND idempotency_key = $2",
            tenant_id,
            idemp_key,
        )
        if existing is not None:
            return dict(existing)
    init_id = await db.fetchval(
        "SELECT id FROM exec_executives WHERE tenant_id = $1 AND role_key = $2",
        tenant_id,
        data["initiator_role"],
    )
    if init_id is None:
        raise NotFound("Initiator executive not found.")
    row = await db.fetchrow(
        """
        INSERT INTO exec_coordination_runs (
            tenant_id, public_id, objective, initiator_executive_id, status,
            max_depth, max_steps, max_retries, delegation_timeout_seconds,
            execution_budget_tokens, idempotency_key, correlation_id, created_by
        )
        VALUES ($1, $2, $3, $4, 'running', $5, $6, $7, $8, $9, $10, $11, $12)
        RETURNING *
        """,
        tenant_id,
        new_public_id("crd"),
        data["objective"].strip(),
        init_id,
        data["max_depth"],
        data["max_steps"],
        data["max_retries"],
        data["delegation_timeout_seconds"],
        data.get("execution_budget_tokens", 50000),
        idemp_key,
        f"corr_{uuid4().hex[:12]}",
        user_id,
    )
    await log_activity(
        tenant_id,
        actor_type="user",
        actor_id=user_id,
        action="exec.coordination.started",
        entity_type="coordination_run",
        entity_id=row["id"],
        details={"objective": row["objective"][:120], "max_depth": row["max_depth"], "max_steps": row["max_steps"]},
    )
    return dict(row)


async def list_coordination_runs(tenant_id: UUID) -> list[dict[str, Any]]:
    await _require_company_tenant(tenant_id)
    runs = await db.fetch(
        """
        SELECT r.*, e.display_name AS initiator_name, e.role_key AS initiator_role
        FROM exec_coordination_runs r
        JOIN exec_executives e ON e.tenant_id = r.tenant_id AND e.id = r.initiator_executive_id
        WHERE r.tenant_id = $1
        ORDER BY r.created_at DESC
        LIMIT 50
        """,
        tenant_id,
    )
    out = []
    for r in runs:
        steps = await db.fetch(
            """
            SELECT s.*, fe.role_key AS from_role, te.role_key AS to_role, ag.name AS to_agent_name,
                   h.state AS handoff_state, h.public_id AS handoff_public_id,
                   h.result->>'summary' AS handoff_result_summary
            FROM exec_coordination_steps s
            JOIN exec_executives fe ON fe.tenant_id = s.tenant_id AND fe.id = s.from_executive_id
            LEFT JOIN exec_executives te ON te.tenant_id = s.tenant_id AND te.id = s.to_executive_id
            LEFT JOIN agents ag ON ag.tenant_id = s.tenant_id AND ag.id = s.to_agent_id
            LEFT JOIN handoffs h ON h.tenant_id = s.tenant_id AND h.id = s.handoff_id
            WHERE s.tenant_id = $1 AND s.run_id = $2
            ORDER BY s.created_at
            """,
            tenant_id,
            r["id"],
        )
        out.append({**dict(r), "steps": [dict(s) for s in steps]})
    return out


async def add_coordination_step(
    tenant_id: UUID,
    user_id: UUID,
    run_id: UUID,
    data: dict[str, Any],
) -> dict[str, Any]:
    await ensure_executive_office(tenant_id, user_id)
    async with db.transaction():
        await db.advisory_xact_lock(f"eldrion.coord.{run_id}")
        run = await db.fetchrow(
            "SELECT * FROM exec_coordination_runs WHERE tenant_id = $1 AND id = $2",
            tenant_id,
            run_id,
        )
        if run is None:
            raise NotFound("Coordination run not found.")
        step_idemp = data.get("idempotency_key")
        if step_idemp:
            existing_step = await db.fetchrow(
                "SELECT * FROM exec_coordination_steps WHERE tenant_id = $1 AND run_id = $2 AND idempotency_key = $3",
                tenant_id,
                run_id,
                step_idemp,
            )
            if existing_step is not None:
                return dict(existing_step)
        if run["status"] in ("cancelled", "completed", "failed"):
            raise Conflict(f"Cannot delegate inside a {run['status']} coordination run.")
        if run["step_count"] >= run["max_steps"]:
            raise Conflict(
                f"Coordination run reached step budget ({run['max_steps']}).",
                code="step_limit_exceeded",
            )

        from_exec = await db.fetchrow(
            """
            SELECT e.id, e.role_key, r.can_delegate_to, r.policy_domain
            FROM exec_executives e
            LEFT JOIN exec_revisions r ON r.tenant_id = e.tenant_id AND r.id = e.active_revision_id
            WHERE e.tenant_id = $1 AND e.id = $2
            """,
            tenant_id,
            data["from_executive_id"],
        )
        if from_exec is None:
            raise NotFound("Source executive not found.")

        parent_depth = -1
        path: list[UUID] = []
        if data.get("parent_step_id"):
            parent = await db.fetchrow(
                """
                SELECT depth, delegation_path
                FROM exec_coordination_steps
                WHERE tenant_id = $1 AND id = $2 AND run_id = $3
                """,
                tenant_id,
                data["parent_step_id"],
                run_id,
            )
            if parent is None:
                raise NotFound("Parent coordination step not found.")
            parent_depth = int(parent["depth"])
            path = list(parent["delegation_path"])

        depth = parent_depth + 1
        if depth > run["max_depth"]:
            raise Conflict(
                f"Delegation depth {depth} exceeds max_depth ({run['max_depth']}).",
                code="depth_limit_exceeded",
            )

        if from_exec["id"] not in path:
            path.append(from_exec["id"])

        to_exec_id = data.get("to_executive_id")
        to_agent_id = data.get("to_agent_id")
        if to_exec_id is None and to_agent_id is None:
            raise BadRequest("Specify at least one target executive or agent.")

        if to_exec_id is not None:
            to_exec = await db.fetchrow(
                "SELECT id, role_key FROM exec_executives WHERE tenant_id = $1 AND id = $2",
                tenant_id,
                to_exec_id,
            )
            if to_exec is None:
                raise NotFound("Target executive not found.")
            # Anti-cycle check: target executive cannot already be on active delegation path.
            if to_exec_id in path:
                raise Conflict(
                    f"Circular delegation blocked: {to_exec['role_key']} is already on the active delegation path.",
                    code="circular_delegation",
                )
            # Mandate delegation allowlist check.
            allowed_roles = list(from_exec["can_delegate_to"] or [])
            if to_exec["role_key"] not in allowed_roles:
                raise Forbidden(
                    f"{from_exec['role_key']} is not authorized to delegate to {to_exec['role_key']}.",
                    code="delegation_not_permitted",
                )
            path.append(to_exec_id)

        delegated_scopes = list(data.get("delegated_scopes") or [])
        if to_agent_id is not None:
            # Verify agent exists AND is explicitly assigned to the source executive's department!
            assignment = await db.fetchrow(
                """
                SELECT a.allowed_scopes
                FROM dept_departments d
                JOIN dept_agent_assignments a
                  ON a.tenant_id = d.tenant_id AND a.department_id = d.id AND a.status = 'active'
                WHERE d.tenant_id = $1 AND d.owner_executive_id = $2 AND a.agent_id = $3
                """,
                tenant_id,
                from_exec["id"],
                to_agent_id,
            )
            if assignment is None:
                raise Forbidden(
                    "Agent must be explicitly assigned to the executive's department before delegation.",
                    code="agent_not_assigned_to_department",
                )
            allowed_agent_scopes = set(assignment["allowed_scopes"] or [])
            if delegated_scopes and allowed_agent_scopes and not set(delegated_scopes).issubset(allowed_agent_scopes):
                raise Forbidden(
                    "Requested delegation scopes exceed the agent's assigned department scopes.",
                    code="scope_escalation_denied",
                )
            if to_agent_id in path:
                raise Conflict("Circular delegation to the same agent blocked.", code="circular_delegation")
            path.append(to_agent_id)

        handoff_id: UUID | None = None
        step_status = "queued"
        if to_agent_id is not None and data.get("dispatch_handoff"):
            ho = await handoffs_service.create_handoff(
                tenant_id,
                agent_id=to_agent_id,
                title=data["instruction"][:180],
                brief=data["instruction"],
                context={
                    "coordination_run_id": str(run_id),
                    "from_executive_id": str(from_exec["id"]),
                    "from_role": from_exec["role_key"],
                    "correlation_id": run["correlation_id"],
                },
                created_by_type="orchestrator",
                created_by_id=user_id,
                idempotency_key=f"coord-{run_id}-{run['step_count'] + 1}",
            )
            handoff_id = UUID(ho["id"]) if isinstance(ho["id"], str) else ho["id"]
            step_status = "delegated"

        step = await db.fetchrow(
            """
            INSERT INTO exec_coordination_steps (
                tenant_id, run_id, parent_step_id, from_executive_id, to_executive_id,
                to_agent_id, handoff_id, depth, delegation_path, instruction, status,
                delegated_scopes, idempotency_key
            )
            VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10, $11, $12, $13)
            RETURNING *
            """,
            tenant_id,
            run_id,
            data.get("parent_step_id"),
            from_exec["id"],
            to_exec_id,
            to_agent_id,
            handoff_id,
            depth,
            path,
            data["instruction"].strip(),
            step_status,
            delegated_scopes,
            step_idemp,
        )
        await db.execute(
            "UPDATE exec_coordination_runs SET step_count = step_count + 1 WHERE tenant_id = $1 AND id = $2",
            tenant_id,
            run_id,
        )
    await log_activity(
        tenant_id,
        actor_type="user",
        actor_id=user_id,
        action="exec.step.delegated",
        entity_type="coordination_step",
        entity_id=step["id"],
        details={
            "run_id": str(run_id),
            "from_role": from_exec["role_key"],
            "depth": depth,
            "handoff_id": str(handoff_id) if handoff_id else None,
        },
    )
    return dict(step)


async def record_step_result(
    tenant_id: UUID,
    user_id: UUID,
    step_id: UUID,
    data: dict[str, Any],
) -> dict[str, Any]:
    await _require_company_tenant(tenant_id)
    async with db.transaction():
        step = await db.fetchrow(
            "SELECT * FROM exec_coordination_steps WHERE tenant_id = $1 AND id = $2",
            tenant_id,
            step_id,
        )
        if step is None:
            raise NotFound("Coordination step not found.")
        run = await db.fetchrow(
            "SELECT * FROM exec_coordination_runs WHERE tenant_id = $1 AND id = $2",
            tenant_id,
            step["run_id"],
        )
        new_status = data["status"]
        retry_count = int(step["retry_count"])
        if new_status in ("failed", "timed_out"):
            retry_count += 1
            if retry_count > int(run["max_retries"]):
                new_status = "escalated"

        # Disagreement detection: blocking objections force `conflict` and escalate run!
        has_conflict = new_status == "conflict" or bool(data.get("blocking_objections"))
        if has_conflict:
            new_status = "conflict"

        verified_by = user_id if new_status == "verified" else None
        updated = await db.fetchrow(
            """
            UPDATE exec_coordination_steps
            SET status = $3,
                retry_count = $4,
                position = $5,
                rationale = $6,
                evidence_refs = $7,
                assumptions = $8,
                risks = $9,
                blocking_objections = $10,
                estimated_cost_usd = $11,
                confidence = $12,
                result_summary = $13,
                error = $14,
                verified_by = $15,
                verified_at = CASE WHEN $15::uuid IS NOT NULL THEN now() ELSE verified_at END
            WHERE tenant_id = $1 AND id = $2
            RETURNING *
            """,
            tenant_id,
            step_id,
            new_status,
            retry_count,
            data["position"],
            data["rationale"],
            data["evidence_refs"],
            data["assumptions"],
            data["risks"],
            data["blocking_objections"],
            data.get("estimated_cost_usd"),
            data.get("confidence"),
            data["result_summary"],
            data["error"],
            verified_by,
        )
        if has_conflict:
            reason = ", ".join(data.get("blocking_objections") or [data["position"]])
            summary = f"Conflict raised on step {step_id}: {reason}"
            await db.execute(
                """
                UPDATE exec_coordination_runs
                SET status = 'conflict_detected', conflict_summary = $3
                WHERE tenant_id = $1 AND id = $2
                """,
                tenant_id,
                run["id"],
                summary[:1000],
            )
        elif new_status == "escalated":
            await db.execute(
                "UPDATE exec_coordination_runs SET status = 'escalated' WHERE tenant_id = $1 AND id = $2",
                tenant_id,
                run["id"],
            )
    return dict(updated)


# ---------------------------------------------------------------------------------------------
# Founder Decision Center (sensitive categories permanently locked to founder approval)
# ---------------------------------------------------------------------------------------------


async def create_decision(tenant_id: UUID, user_id: UUID, data: dict[str, Any]) -> dict[str, Any]:
    await ensure_executive_office(tenant_id, user_id)
    cat = data["category"]
    req_approval = True if cat in SENSITIVE_CATEGORIES else bool(data["requires_founder_approval"])
    # Also respect Phase 0 workspace_policies locked flag for matching domain.
    policy_locked = await db.fetchval(
        "SELECT locked_approval FROM workspace_policies WHERE tenant_id = $1 AND domain = $2 LIMIT 1",
        tenant_id,
        cat,
    )
    if policy_locked:
        req_approval = True

    try:
        row = await db.fetchrow(
            """
            INSERT INTO exec_decisions (
                tenant_id, public_id, run_id, department_id, requesting_executive_id,
                category, title, summary, justification, evidence_refs, assumptions,
                expected_benefits, risks, estimated_cost_usd, conflicting_positions,
                required_action, requires_founder_approval, status
            )
            VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10, $11, $12, $13, $14, $15, $16, $17, 'pending')
            RETURNING *
            """,
            tenant_id,
            new_public_id("dec"),
            data.get("run_id"),
            data.get("department_id"),
            data["requesting_executive_id"],
            cat,
            data["title"].strip(),
            data["summary"],
            data["justification"],
            data["evidence_refs"],
            data["assumptions"],
            data["expected_benefits"],
            data["risks"],
            data.get("estimated_cost_usd"),
            data["conflicting_positions"],
            data["required_action"],
            req_approval,
        )
    except ForeignKeyViolationError as exc:
        raise BadRequest("Referenced executive, department, or run does not exist in this workspace.") from exc
    await log_activity(
        tenant_id,
        actor_type="user",
        actor_id=user_id,
        action="exec.decision.proposed",
        entity_type="decision",
        entity_id=row["id"],
        details={"category": cat, "title": row["title"], "requires_founder_approval": req_approval},
    )
    return dict(row)


async def decide_decision(
    tenant_id: UUID,
    user_id: UUID,
    decision_id: UUID,
    *,
    decision: str,
    founder_rationale: str = "",
    actual_outcome: str = "",
) -> dict[str, Any]:
    """Only the workspace owner (founder) may decide pending founder approvals."""
    tenant = await _require_company_tenant(tenant_id)
    if tenant["owner_user_id"] != user_id:
        raise Forbidden("Only the founder may decide executive approvals.", code="founder_authority_required")
    row = await db.fetchrow(
        """
        UPDATE exec_decisions
        SET status = $3,
            decided_by = $4,
            decided_at = now(),
            founder_rationale = $5,
            actual_outcome = $6
        WHERE tenant_id = $1 AND id = $2
        RETURNING *
        """,
        tenant_id,
        decision_id,
        decision,
        user_id,
        founder_rationale,
        actual_outcome,
    )
    if row is None:
        raise NotFound("Decision not found.")
    await log_activity(
        tenant_id,
        actor_type="user",
        actor_id=user_id,
        action=f"exec.decision.{decision}",
        entity_type="decision",
        entity_id=decision_id,
        details={"category": row["category"], "title": row["title"]},
    )
    return dict(row)


async def list_decision_center(tenant_id: UUID) -> dict[str, Any]:
    tenant = await _require_company_tenant(tenant_id)
    decisions = await db.fetch(
        """
        SELECT dec.*, e.role_key AS requesting_role, e.display_name AS requesting_name,
               d.name AS department_name
        FROM exec_decisions dec
        JOIN exec_executives e ON e.tenant_id = dec.tenant_id AND e.id = dec.requesting_executive_id
        LEFT JOIN dept_departments d ON d.tenant_id = dec.tenant_id AND d.id = dec.department_id
        WHERE dec.tenant_id = $1
        ORDER BY (dec.status = 'pending') DESC, dec.created_at DESC
        """,
        tenant_id,
    )
    connector_rows = await db.fetch(
        """
        SELECT a.id, a.public_id, a.kind, a.title, a.summary, a.status, a.payload,
               a.result, a.error, a.created_at, a.decided_at, a.expires_at,
               a.agent_id, ag.name AS agent_name, a.link_id, l.label AS link_label,
               a.handoff_id, (a.status = 'pending' AND a.expires_at IS NOT NULL AND a.expires_at <= now())
                   AS is_expired
        FROM approvals a
        LEFT JOIN agents ag ON ag.tenant_id = a.tenant_id AND ag.id = a.agent_id
        LEFT JOIN agent_links l ON l.tenant_id = a.tenant_id AND l.id = a.link_id
        WHERE a.tenant_id = $1
        ORDER BY (a.status = 'pending') DESC, a.created_at DESC
        LIMIT 100
        """,
        tenant_id,
    )
    connector_approvals = []
    pending_connector = 0
    for a in connector_rows:
        payload = a["payload"] or {}
        if a["status"] == "pending" and not a["is_expired"]:
            pending_connector += 1
        connector_approvals.append(
            {
                **dict(a),
                "workspace_name": tenant["name"],
                "toolkit": payload.get("toolkit"),
                "tool": payload.get("tool"),
                "requested_scope": payload.get("scope") or payload.get("tool") or a["kind"],
            }
        )
    pending_decisions = sum(1 for d in decisions if d["status"] == "pending")
    return {
        "decisions": [dict(d) for d in decisions],
        "connector_approvals": connector_approvals,
        "pending_decisions_count": pending_decisions,
        "pending_connector_approvals_count": pending_connector,
        "pending_total": pending_decisions + pending_connector,
    }


# ---------------------------------------------------------------------------------------------
# Evidence-Based Executive Reports (grounded in Phase 2 Scoped Intelligence Core)
# ---------------------------------------------------------------------------------------------


async def generate_report(
    tenant_id: UUID,
    user_id: UUID,
    *,
    executive_id: UUID,
    period: str,
    kind: str,
    query: str,
) -> dict[str, Any]:
    await ensure_executive_office(tenant_id, user_id)
    ex = await db.fetchrow(
        "SELECT id, role_key, display_name FROM exec_executives WHERE tenant_id = $1 AND id = $2",
        tenant_id,
        executive_id,
    )
    if ex is None:
        raise NotFound("Executive not found.")
    dept = await db.fetchrow(
        "SELECT id, name FROM dept_departments WHERE tenant_id = $1 AND owner_executive_id = $2 LIMIT 1",
        tenant_id,
        executive_id,
    )

    # Strictly company-scoped context ONLY (include_shared=False by default for zero leakage!)
    bundle = await intel_service.assemble_context(tenant_id, query, limit=6, include_shared=False)
    verified_facts = [
        {"citation": s.get("citation_id"), "title": s["title"]}
        for s in bundle["sources"]
        if s["provenance"] in ("verified", "approved_decision")
    ]
    user_inputs = [
        {"citation": s.get("citation_id"), "title": s["title"]}
        for s in bundle["sources"]
        if s["provenance"] == "user_provided"
    ]
    suggestions = [
        {"citation": s.get("citation_id"), "title": s["title"]}
        for s in bundle["sources"]
        if s["provenance"] == "agent_suggestion"
    ]
    approved = await db.fetch(
        """
        SELECT public_id, title, category, decided_at
        FROM exec_decisions
        WHERE tenant_id = $1 AND status = 'approved'
        ORDER BY decided_at DESC
        LIMIT 5
        """,
        tenant_id,
    )
    blockers = await db.fetch(
        "SELECT title, blockers FROM dept_objectives WHERE tenant_id = $1 AND status IN ('blocked', 'at_risk') LIMIT 5",
        tenant_id,
    )
    summary = (
        f"{ex['display_name']} brief for {period}: "
        f"{len(verified_facts)} verified fact(s), {len(user_inputs)} user input(s), "
        f"{len(suggestions)} suggestion(s), {len(approved)} approved decision(s), "
        f"{len(blockers)} blocked/at-risk objective(s)."
    )
    row = await db.fetchrow(
        """
        INSERT INTO exec_reports (
            tenant_id, public_id, executive_id, department_id, period, kind, title, summary,
            verified_facts, user_inputs, assumptions, recommendations, approved_decisions,
            risks_blockers, context_snapshot
        )
        VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10, $11, $12, $13, $14, $15)
        RETURNING *
        """,
        tenant_id,
        new_public_id("rpt"),
        executive_id,
        dept["id"] if dept else None,
        period,
        kind,
        f"{ex['display_name']} — {period} {kind.replace('_', ' ').title()}",
        summary,
        verified_facts,
        user_inputs,
        [],
        suggestions,
        [
            {"public_id": a["public_id"], "title": a["title"], "category": a["category"]}
            for a in approved
        ],
        [{"title": b["title"], "blockers": b["blockers"]} for b in blockers],
        bundle["context_text"],
    )
    return dict(row)


async def list_reports(tenant_id: UUID) -> list[dict[str, Any]]:
    await _require_company_tenant(tenant_id)
    rows = await db.fetch(
        """
        SELECT r.*, e.display_name AS executive_name, e.role_key AS executive_role
        FROM exec_reports r
        JOIN exec_executives e ON e.tenant_id = r.tenant_id AND e.id = r.executive_id
        WHERE r.tenant_id = $1
        ORDER BY r.created_at DESC
        LIMIT 30
        """,
        tenant_id,
    )
    return [dict(r) for r in rows]
