"""Phase 4 execution engine, AI workforce discovery, deliverables, and operational monitoring.

Reuses Demarly's `agents`, `handoffs`, `intelligence.service.assemble_context`, `activity`,
`orchestrator.settings`, and `jobs`. Never emits fake/hardcoded AI execution responses.
"""

from __future__ import annotations

from datetime import date
from typing import Any
from uuid import UUID

from asyncpg import ForeignKeyViolationError

from demarly import db
from demarly.activity import log_activity
from demarly.errors import BadRequest, Conflict, Forbidden, NotFound
from demarly.features.handoffs import service as handoffs_service
from demarly.features.intelligence import service as intel_service
from demarly.ids import new_public_id
from demarly.jobs import enqueue

from . import llm_executor, service

RUN_OBJECTIVE_JOB = "executives.run_objective"


async def list_workforce(tenant_id: UUID) -> list[dict[str, Any]]:
    """Discover real Demarly agents, capabilities, availability, open handoffs, and dept links."""
    await service._require_company_tenant(tenant_id)
    rows = await db.fetch(
        """
        SELECT a.id, a.public_id, a.name, a.title, a.capabilities, a.adapter_type, a.status,
               a.is_orchestrator, a.last_seen_at,
               (SELECT count(*) FROM handoffs h
                WHERE h.tenant_id = a.tenant_id AND h.agent_id = a.id
                  AND h.state IN ('queued', 'sent', 'accepted', 'working', 'needs_input'))::int
                    AS open_handoffs,
               COALESCE(
                   (SELECT json_agg(json_build_object(
                        'department_id', d.id,
                        'department_name', d.name,
                        'role_label', da.role_label,
                        'allowed_scopes', da.allowed_scopes
                    ) ORDER BY d.name)
                    FROM dept_agent_assignments da
                    JOIN dept_departments d
                      ON d.tenant_id = da.tenant_id AND d.id = da.department_id
                    WHERE da.tenant_id = a.tenant_id AND da.agent_id = a.id AND da.status = 'active'),
                   '[]'::json
               ) AS departments
        FROM agents a
        WHERE a.tenant_id = $1 AND a.archived_at IS NULL
        ORDER BY a.is_orchestrator DESC, lower(a.name)
        """,
        tenant_id,
    )
    out = []
    for r in rows:
        item = dict(r)
        if isinstance(item["departments"], str):
            import json

            item["departments"] = json.loads(item["departments"])
        out.append(item)
    return out


async def list_deliverables(tenant_id: UUID, *, kind: str | None = None) -> list[dict[str, Any]]:
    await service._require_company_tenant(tenant_id)
    rows = await db.fetch(
        """
        SELECT del.*, e.display_name AS author_name, e.role_key AS author_role,
               d.name AS department_name
        FROM exec_deliverables del
        LEFT JOIN exec_executives e
          ON e.tenant_id = del.tenant_id AND e.id = del.author_executive_id
        LEFT JOIN dept_departments d
          ON d.tenant_id = del.tenant_id AND d.id = del.department_id
        WHERE del.tenant_id = $1 AND ($2::text IS NULL OR del.kind = $2)
        ORDER BY del.created_at DESC
        LIMIT 100
        """,
        tenant_id,
        kind,
    )
    return [dict(r) for r in rows]


async def create_deliverable(tenant_id: UUID, user_id: UUID, data: dict[str, Any]) -> dict[str, Any]:
    await service.ensure_executive_office(tenant_id, user_id)
    try:
        row = await db.fetchrow(
            """
            INSERT INTO exec_deliverables (
                tenant_id, public_id, kind, title, summary, body_markdown,
                provenance_citations, author_executive_id, department_id, run_id,
                linked_project_id, created_by
            )
            VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10, $11, $12)
            RETURNING *
            """,
            tenant_id,
            new_public_id("dlv"),
            data["kind"],
            data["title"].strip(),
            data.get("summary", ""),
            data.get("body_markdown", ""),
            data.get("provenance_citations") or [],
            data.get("author_executive_id"),
            data.get("department_id"),
            data.get("run_id"),
            data.get("linked_project_id"),
            user_id,
        )
    except ForeignKeyViolationError as exc:
        raise BadRequest("Referenced executive, department, run, or project not found.") from exc
    await log_activity(
        tenant_id,
        actor_type="user",
        actor_id=user_id,
        action="exec.deliverable.created",
        entity_type="deliverable",
        entity_id=row["id"],
        details={"kind": row["kind"], "title": row["title"]},
    )
    return dict(row)


async def update_deliverable(
    tenant_id: UUID, user_id: UUID, deliverable_id: UUID, patch: dict[str, Any]
) -> dict[str, Any]:
    await service._require_company_tenant(tenant_id)
    sets, args = [], [tenant_id, deliverable_id]
    for col in ("title", "summary", "body_markdown", "status"):
        if col in patch and patch[col] is not None:
            args.append(patch[col])
            sets.append(f"{col} = ${len(args)}")
    if not sets:
        row = await db.fetchrow(
            "SELECT * FROM exec_deliverables WHERE tenant_id = $1 AND id = $2",
            tenant_id,
            deliverable_id,
        )
    else:
        row = await db.fetchrow(
            f"UPDATE exec_deliverables SET {', '.join(sets)} WHERE tenant_id = $1 AND id = $2 RETURNING *",
            *args,
        )
    if row is None:
        raise NotFound("Deliverable not found.")
    await log_activity(
        tenant_id,
        actor_type="user",
        actor_id=user_id,
        action="exec.deliverable.updated",
        entity_type="deliverable",
        entity_id=deliverable_id,
        details={"status": row["status"]},
    )
    return dict(row)


async def _record_alert(
    tenant_id: UUID,
    *,
    alert_kind: str,
    severity: str,
    entity_type: str,
    entity_id: str,
    dedupe_key: str,
    title: str,
    details: str = "",
    finding_type: str = "risk",
    confidence: str = "high",
    evidence_refs: list[dict[str, Any]] | None = None,
    recommended_action: str = "",
    responsible_executive_id: UUID | None = None,
    requires_founder_approval: bool = False,
) -> bool:
    inserted = await db.fetchval(
        """
        INSERT INTO exec_operational_alerts (
            tenant_id, alert_kind, severity, entity_type, entity_id, dedupe_key, title, details,
            finding_type, confidence, evidence_refs, recommended_action,
            responsible_executive_id, requires_founder_approval
        )
        VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10, $11, $12, $13, $14)
        ON CONFLICT (tenant_id, dedupe_key) WHERE resolved_at IS NULL DO NOTHING
        RETURNING id
        """,
        tenant_id,
        alert_kind,
        severity,
        entity_type,
        entity_id,
        dedupe_key,
        title[:240],
        details[:1000],
        finding_type,
        confidence,
        evidence_refs or [],
        recommended_action[:1000],
        responsible_executive_id,
        requires_founder_approval,
    )
    return inserted is not None


async def sweep_operational_alerts(tenant_id: UUID) -> dict[str, int]:
    """Proactive Intelligence sweep across company operations (Phase 5D).

    Every finding records real DB evidence/provenance, severity, confidence, responsible
    executive, recommended next action, and whether founder approval is required.
    """
    await service._require_company_tenant(tenant_id)
    today = date.today()
    created = 0

    exec_map_rows = await db.fetch(
        "SELECT role_key, id FROM exec_executives WHERE tenant_id = $1",
        tenant_id,
    )
    exec_by_role: dict[str, UUID] = {r["role_key"]: r["id"] for r in exec_map_rows}
    ceo_id = exec_by_role.get("ceo")
    coo_id = exec_by_role.get("coo") or ceo_id
    cto_id = exec_by_role.get("cto") or ceo_id
    cpo_id = exec_by_role.get("cpo") or ceo_id
    cso_id = exec_by_role.get("cso") or ceo_id
    chro_id = exec_by_role.get("chro") or coo_id

    # 1. Overdue tasks
    overdue_tasks = await db.fetch(
        """
        SELECT id, public_id, title, due_date, owner_executive_id FROM work_tasks
        WHERE tenant_id = $1 AND status NOT IN ('done', 'cancelled')
          AND due_date IS NOT NULL AND due_date < $2
        LIMIT 50
        """,
        tenant_id,
        today,
    )
    for t in overdue_tasks:
        created += int(
            await _record_alert(
                tenant_id,
                alert_kind="overdue_task",
                severity="warning",
                entity_type="task",
                entity_id=str(t["id"]),
                dedupe_key=f"overdue_task:{t['id']}",
                title=f"Overdue task: {t['title']}",
                details=f"Due date {t['due_date'].isoformat()}",
                finding_type="delay",
                confidence="high",
                evidence_refs=[{"source": "work_tasks", "public_id": t["public_id"], "due_date": str(t["due_date"])}],
                recommended_action="Reassign, unblock, or update target due date.",
                responsible_executive_id=t["owner_executive_id"] or coo_id,
            )
        )

    # 2. Overdue & blocked OKRs + department bottleneck detection
    okr_rows = await db.fetch(
        """
        SELECT id, department_id, owner_executive_id, title, status, due_date, blockers
        FROM dept_objectives
        WHERE tenant_id = $1 AND archived_at IS NULL
          AND (status = 'blocked' OR (status NOT IN ('achieved', 'missed') AND due_date < $2))
        LIMIT 50
        """,
        tenant_id,
        today,
    )
    dept_issue_counts: dict[UUID, int] = {}
    for o in okr_rows:
        dept_issue_counts[o["department_id"]] = dept_issue_counts.get(o["department_id"], 0) + 1
        is_blocked = o["status"] == "blocked"
        kind = "blocked_okr" if is_blocked else "overdue_okr"
        created += int(
            await _record_alert(
                tenant_id,
                alert_kind=kind,
                severity="critical" if is_blocked else "warning",
                entity_type="objective",
                entity_id=str(o["id"]),
                dedupe_key=f"{kind}:{o['id']}",
                title=f"{'Blocked' if is_blocked else 'Overdue'} OKR: {o['title']}",
                details=o["blockers"] or (f"Due {o['due_date']}" if o["due_date"] else ""),
                finding_type="bottleneck" if is_blocked else "delay",
                confidence="high",
                evidence_refs=[{"source": "dept_objectives", "id": str(o["id"]), "status": o["status"]}],
                recommended_action="Convene responsible executive to clear blocker or adjust OKR scope.",
                responsible_executive_id=o["owner_executive_id"] or ceo_id,
            )
        )

    for dept_id, cnt in dept_issue_counts.items():
        if cnt >= 2:
            dept = await db.fetchrow(
                "SELECT id, name, owner_executive_id FROM dept_departments WHERE tenant_id = $1 AND id = $2",
                tenant_id,
                dept_id,
            )
            if dept is not None:
                created += int(
                    await _record_alert(
                        tenant_id,
                        alert_kind="department_bottleneck",
                        severity="critical",
                        entity_type="department",
                        entity_id=str(dept_id),
                        dedupe_key=f"department_bottleneck:{dept_id}",
                        title=f"Department bottleneck: {dept['name']} ({cnt} blocked/overdue OKRs)",
                        details=f"{cnt} active objectives require immediate executive review.",
                        finding_type="bottleneck",
                        confidence="high",
                        evidence_refs=[{"source": "dept_objectives", "department": dept["name"], "count": cnt}],
                        recommended_action="Rebalance workforce assignments and escalate cross-department blockers.",
                        responsible_executive_id=dept["owner_executive_id"] or coo_id,
                    )
                )

    # 3. Project delays & critical-priority projects with zero progress
    projects = await db.fetch(
        """
        SELECT p.id, p.public_id, p.title, p.priority, p.target_date,
               (SELECT count(*) FROM work_milestones m
                WHERE m.tenant_id = p.tenant_id AND m.project_id = p.id)::int AS milestone_total,
               (SELECT count(*) FROM work_milestones m
                WHERE m.tenant_id = p.tenant_id AND m.project_id = p.id AND m.status = 'completed')::int
                    AS milestone_done
        FROM work_projects p
        WHERE p.tenant_id = $1 AND p.status = 'active'
        LIMIT 50
        """,
        tenant_id,
    )
    for p in projects:
        if p["target_date"] and p["target_date"] < today:
            created += int(
                await _record_alert(
                    tenant_id,
                    alert_kind="project_delay",
                    severity="critical" if p["priority"] in ("critical", "high") else "warning",
                    entity_type="project",
                    entity_id=str(p["id"]),
                    dedupe_key=f"project_delay:{p['id']}",
                    title=f"Delayed project: {p['title']}",
                    details=f"Target date {p['target_date'].isoformat()} passed ({p['priority']} priority).",
                    finding_type="delay",
                    confidence="high",
                    evidence_refs=[
                        {"source": "work_projects", "public_id": p["public_id"], "target_date": str(p["target_date"])}
                    ],
                    recommended_action="Review milestones and revise timeline or resource allocation.",
                    responsible_executive_id=coo_id,
                )
            )
        if p["priority"] == "critical" and p["milestone_total"] > 0 and p["milestone_done"] == 0:
            created += int(
                await _record_alert(
                    tenant_id,
                    alert_kind="priority_change",
                    severity="warning",
                    entity_type="project",
                    entity_id=str(p["id"]),
                    dedupe_key=f"priority_change:{p['id']}",
                    title=f"Critical priority with no completed milestones: {p['title']}",
                    details=f"0/{p['milestone_total']} milestones completed.",
                    finding_type="priority_change",
                    confidence="medium",
                    evidence_refs=[
                        {
                            "source": "work_milestones",
                            "project": p["public_id"],
                            "completed": 0,
                            "total": p["milestone_total"],
                        }
                    ],
                    recommended_action="Confirm executive sponsorship or re-prioritize milestones.",
                    responsible_executive_id=ceo_id,
                )
            )

    # 4. Unassigned active work
    unassigned = await db.fetch(
        """
        SELECT id, public_id, title, priority FROM work_tasks
        WHERE tenant_id = $1 AND status IN ('todo', 'in_progress', 'blocked')
          AND owner_user_id IS NULL AND owner_executive_id IS NULL
          AND assigned_agent_id IS NULL AND handoff_id IS NULL
        LIMIT 25
        """,
        tenant_id,
    )
    for t in unassigned:
        created += int(
            await _record_alert(
                tenant_id,
                alert_kind="unassigned_work",
                severity="warning" if t["priority"] in ("critical", "high") else "info",
                entity_type="task",
                entity_id=str(t["id"]),
                dedupe_key=f"unassigned_work:{t['id']}",
                title=f"Unassigned task: {t['title']}",
                details=f"Priority: {t['priority']}. No owner user, executive, or agent assigned.",
                finding_type="resource",
                confidence="high",
                evidence_refs=[{"source": "work_tasks", "public_id": t["public_id"]}],
                recommended_action="Assign an owner executive or dispatch to a department agent.",
                responsible_executive_id=coo_id,
            )
        )

    # 5. Task dependency conflicts (open task blocked by cancelled or overdue dependency)
    dep_conflicts = await db.fetch(
        """
        SELECT t.id AS task_id, t.public_id AS task_pub, t.title AS task_title,
               dep.public_id AS dep_pub, dep.title AS dep_title, dep.status AS dep_status
        FROM work_task_dependencies d
        JOIN work_tasks t ON t.tenant_id = d.tenant_id AND t.id = d.task_id
        JOIN work_tasks dep ON dep.tenant_id = d.tenant_id AND dep.id = d.depends_on_task_id
        WHERE d.tenant_id = $1
          AND t.status NOT IN ('done', 'cancelled')
          AND (dep.status = 'cancelled' OR (dep.due_date IS NOT NULL AND dep.due_date < $2 AND dep.status <> 'done'))
        LIMIT 25
        """,
        tenant_id,
        today,
    )
    for dc in dep_conflicts:
        created += int(
            await _record_alert(
                tenant_id,
                alert_kind="dependency_conflict",
                severity="warning",
                entity_type="task",
                entity_id=str(dc["task_id"]),
                dedupe_key=f"dependency_conflict:{dc['task_id']}:{dc['dep_pub']}",
                title=f"Dependency conflict: {dc['task_title']}",
                details=f"Depends on {dc['dep_title']} ({dc['dep_status']}).",
                finding_type="conflict",
                confidence="high",
                evidence_refs=[
                    {"source": "work_task_dependencies", "task": dc["task_pub"], "depends_on": dc["dep_pub"]}
                ],
                recommended_action="Resolve or detach blocking dependency before continuing task execution.",
                responsible_executive_id=coo_id,
            )
        )

    # 6. Failed/escalated steps + repeated failure pattern
    failed_steps = await db.fetch(
        """
        SELECT id, run_id, error, status FROM exec_coordination_steps
        WHERE tenant_id = $1 AND status IN ('failed', 'timed_out', 'escalated')
        LIMIT 50
        """,
        tenant_id,
    )
    run_fail_counts: dict[UUID, int] = {}
    for s in failed_steps:
        run_fail_counts[s["run_id"]] = run_fail_counts.get(s["run_id"], 0) + 1
        created += int(
            await _record_alert(
                tenant_id,
                alert_kind="failed_step",
                severity="critical" if s["status"] == "escalated" else "warning",
                entity_type="coordination_step",
                entity_id=str(s["id"]),
                dedupe_key=f"failed_step:{s['id']}",
                title=f"Coordination step {s['status']}",
                details=s["error"][:400],
                finding_type="risk",
                confidence="high",
                evidence_refs=[{"source": "exec_coordination_steps", "id": str(s["id"]), "run_id": str(s["run_id"])}],
                recommended_action="Inspect provider/error details and retry or cancel the failed step.",
                responsible_executive_id=cto_id,
            )
        )
    for rid, cnt in run_fail_counts.items():
        if cnt >= 2:
            created += int(
                await _record_alert(
                    tenant_id,
                    alert_kind="repeated_failure",
                    severity="critical",
                    entity_type="coordination_run",
                    entity_id=str(rid),
                    dedupe_key=f"repeated_failure:{rid}",
                    title=f"Repeated execution failures in run ({cnt} steps)",
                    details="Multiple failed or timed-out steps detected in the same coordination run.",
                    finding_type="risk",
                    confidence="high",
                    evidence_refs=[{"source": "exec_coordination_runs", "id": str(rid), "failed_steps": cnt}],
                    recommended_action="Check LLM provider health/rate limits before retrying remaining steps.",
                    responsible_executive_id=cto_id,
                )
            )

    # 7. Emerging risks (unresolved executive conflict runs)
    conflict_runs = await db.fetch(
        """
        SELECT id, public_id, objective, conflict_summary FROM exec_coordination_runs
        WHERE tenant_id = $1 AND status = 'conflict_detected'
        LIMIT 25
        """,
        tenant_id,
    )
    for cr in conflict_runs:
        created += int(
            await _record_alert(
                tenant_id,
                alert_kind="emerging_risk",
                severity="critical",
                entity_type="coordination_run",
                entity_id=str(cr["id"]),
                dedupe_key=f"emerging_risk:{cr['id']}",
                title=f"Executive conflict requires review: {cr['objective'][:140]}",
                details=cr["conflict_summary"][:400],
                finding_type="conflict",
                confidence="high",
                evidence_refs=[{"source": "exec_coordination_runs", "public_id": cr["public_id"]}],
                recommended_action="Review conflicting executive positions and decide via Founder Decision Center.",
                responsible_executive_id=cso_id,
                requires_founder_approval=True,
            )
        )

    # 8. Resource constraints (agent overloaded with >= 3 open handoffs)
    overloaded = await db.fetch(
        """
        SELECT a.id, a.public_id, a.name, count(h.id)::int AS open_count
        FROM agents a
        JOIN handoffs h ON h.tenant_id = a.tenant_id AND h.agent_id = a.id
        WHERE a.tenant_id = $1 AND a.archived_at IS NULL
          AND h.state IN ('queued', 'sent', 'accepted', 'working', 'needs_input')
        GROUP BY a.id
        HAVING count(h.id) >= 3
        LIMIT 20
        """,
        tenant_id,
    )
    for ag in overloaded:
        created += int(
            await _record_alert(
                tenant_id,
                alert_kind="resource_constraint",
                severity="warning",
                entity_type="agent",
                entity_id=str(ag["id"]),
                dedupe_key=f"resource_constraint:{ag['id']}",
                title=f"Resource constraint: {ag['name']} ({ag['open_count']} open handoffs)",
                details="Agent queue depth suggests capacity strain.",
                finding_type="resource",
                confidence="medium",
                evidence_refs=[{"source": "handoffs", "agent": ag["public_id"], "open_handoffs": ag["open_count"]}],
                recommended_action="Redistribute handoffs or assign another department specialist.",
                responsible_executive_id=chro_id,
            )
        )

    # 9. Opportunities (active OKRs with >= 80% progress ready for completion review)
    high_progress = await db.fetch(
        """
        SELECT o.id, o.title, o.owner_executive_id,
               avg(CASE WHEN k.target_value <> k.baseline_value
                        THEN GREATEST(0, LEAST(100, (k.current_value - k.baseline_value)
                             / (k.target_value - k.baseline_value) * 100))
                        ELSE 0 END)::numeric(5,1) AS avg_pct
        FROM dept_objectives o
        JOIN dept_key_results k ON k.tenant_id = o.tenant_id AND k.objective_id = o.id AND k.archived_at IS NULL
        WHERE o.tenant_id = $1 AND o.archived_at IS NULL AND o.status = 'active'
        GROUP BY o.id
        HAVING avg(CASE WHEN k.target_value <> k.baseline_value
                        THEN GREATEST(0, LEAST(100, (k.current_value - k.baseline_value)
                             / (k.target_value - k.baseline_value) * 100))
                        ELSE 0 END) >= 80
        LIMIT 15
        """,
        tenant_id,
    )
    for hp in high_progress:
        created += int(
            await _record_alert(
                tenant_id,
                alert_kind="opportunity",
                severity="info",
                entity_type="objective",
                entity_id=str(hp["id"]),
                dedupe_key=f"opportunity:{hp['id']}",
                title=f"Ready for completion review: {hp['title']} ({hp['avg_pct']}%)",
                details="Key results indicate strong progress — gather evidence to finalize or accelerate launch.",
                finding_type="opportunity",
                confidence="medium",
                evidence_refs=[
                    {"source": "dept_key_results", "objective_id": str(hp["id"]), "pct": float(hp["avg_pct"])}
                ],
                recommended_action="Attach final evidence and consider moving to next milestone or launch decision.",
                responsible_executive_id=hp["owner_executive_id"] or cpo_id,
            )
        )

    # 10. Pending approvals
    pending_aprs = await db.fetch(
        """
        SELECT id, public_id, title FROM approvals
        WHERE tenant_id = $1 AND status = 'pending' AND (expires_at IS NULL OR expires_at > now())
        LIMIT 50
        """,
        tenant_id,
    )
    for a in pending_aprs:
        created += int(
            await _record_alert(
                tenant_id,
                alert_kind="pending_approval",
                severity="info",
                entity_type="approval",
                entity_id=str(a["id"]),
                dedupe_key=f"pending_approval:{a['id']}",
                title=f"Pending connector approval: {a['title']}",
                finding_type="approval",
                confidence="high",
                evidence_refs=[{"source": "approvals", "public_id": a["public_id"]}],
                recommended_action="Approve or reject in the Founder Decision Center.",
                responsible_executive_id=ceo_id,
                requires_founder_approval=True,
            )
        )

    return {"created": created}


async def list_operational_alerts(tenant_id: UUID, *, include_resolved: bool = False) -> list[dict[str, Any]]:
    await service._require_company_tenant(tenant_id)
    rows = await db.fetch(
        """
        SELECT a.*, e.role_key AS responsible_role, e.display_name AS responsible_name
        FROM exec_operational_alerts a
        LEFT JOIN exec_executives e
          ON e.tenant_id = a.tenant_id AND e.id = a.responsible_executive_id
        WHERE a.tenant_id = $1 AND ($2::boolean OR a.resolved_at IS NULL)
        ORDER BY a.resolved_at NULLS FIRST,
                 CASE a.severity WHEN 'critical' THEN 0 WHEN 'warning' THEN 1 ELSE 2 END,
                 a.created_at DESC
        LIMIT 100
        """,
        tenant_id,
        include_resolved,
    )
    return [dict(r) for r in rows]


async def dispatch_step_handoff(
    tenant_id: UUID,
    user_id: UUID,
    step_id: UUID,
    *,
    agent_id: UUID,
    delegated_scopes: list[str] | None = None,
    idempotency_key: str | None = None,
) -> dict[str, Any]:
    """Manually dispatch a coordination step to an authorized department agent as a Demarly handoff."""
    await service._require_company_tenant(tenant_id)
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
        if run["status"] == "cancelled" or step["status"] == "cancelled":
            raise Conflict("Cannot dispatch a cancelled step.", code="run_cancelled")
        if step["handoff_id"] is not None:
            existing_ho = await handoffs_service.get_handoff(tenant_id, step["handoff_id"])
            return {**dict(step), "handoff_state": existing_ho["state"] if existing_ho else None}

        # Verify agent belongs to the source executive's department and scopes stay within ceiling.
        assignment = await db.fetchrow(
            """
            SELECT a.allowed_scopes
            FROM dept_departments d
            JOIN dept_agent_assignments a
              ON a.tenant_id = d.tenant_id AND a.department_id = d.id AND a.status = 'active'
            WHERE d.tenant_id = $1 AND d.owner_executive_id = $2 AND a.agent_id = $3
            """,
            tenant_id,
            step["from_executive_id"],
            agent_id,
        )
        if assignment is None:
            raise Forbidden(
                "Agent must be explicitly assigned to the executive's department before dispatch.",
                code="agent_not_assigned_to_department",
            )
        req_scopes = list(delegated_scopes or [])
        allowed_scopes = set(assignment["allowed_scopes"] or [])
        if req_scopes and allowed_scopes and not set(req_scopes).issubset(allowed_scopes):
            raise Forbidden(
                "Requested delegation scopes exceed the agent's assigned department scopes.",
                code="scope_escalation_denied",
            )
        ho = await handoffs_service.create_handoff(
            tenant_id,
            agent_id=agent_id,
            title=step["instruction"][:180],
            brief=step["instruction"],
            context={
                "coordination_run_id": str(run["id"]),
                "coordination_step_id": str(step["id"]),
                "from_executive_id": str(step["from_executive_id"]),
                "correlation_id": run["correlation_id"],
            },
            created_by_type="orchestrator",
            created_by_id=user_id,
            idempotency_key=idempotency_key or f"step-dispatch-{step_id}",
        )
        handoff_id = UUID(ho["id"]) if isinstance(ho["id"], str) else ho["id"]
        updated = await db.fetchrow(
            """
            UPDATE exec_coordination_steps
            SET to_agent_id = $3, handoff_id = $4, status = 'delegated',
                delegated_scopes = $5, started_at = COALESCE(started_at, now())
            WHERE tenant_id = $1 AND id = $2
            RETURNING *
            """,
            tenant_id,
            step_id,
            agent_id,
            handoff_id,
            req_scopes,
        )
    await log_activity(
        tenant_id,
        actor_type="user",
        actor_id=user_id,
        action="exec.step.handoff_dispatched",
        entity_type="coordination_step",
        entity_id=step_id,
        details={"agent_id": str(agent_id), "handoff_id": str(handoff_id)},
    )
    return {**dict(updated), "handoff_state": ho.get("state"), "handoff_public_id": ho.get("public_id")}


async def retry_coordination_step(tenant_id: UUID, user_id: UUID, step_id: UUID) -> dict[str, Any]:
    """Create a recovery attempt step linked to a failed/timed_out/escalated step."""
    await service._require_company_tenant(tenant_id)
    async with db.transaction():
        step = await db.fetchrow(
            "SELECT * FROM exec_coordination_steps WHERE tenant_id = $1 AND id = $2",
            tenant_id,
            step_id,
        )
        if step is None:
            raise NotFound("Coordination step not found.")
        if step["status"] not in ("failed", "timed_out", "escalated"):
            raise Conflict(
                f"Only failed, timed_out, or escalated steps can be retried (got {step['status']}).",
                code="step_not_retryable",
            )
        run = await db.fetchrow(
            "SELECT * FROM exec_coordination_runs WHERE tenant_id = $1 AND id = $2",
            tenant_id,
            step["run_id"],
        )
        if run["status"] == "cancelled":
            raise Conflict("Cannot retry a step inside a cancelled run.", code="run_cancelled")
        if run["step_count"] >= run["max_steps"]:
            raise Conflict(f"Coordination run reached step budget ({run['max_steps']}).", code="step_limit_exceeded")

        new_step = await db.fetchrow(
            """
            INSERT INTO exec_coordination_steps (
                tenant_id, run_id, parent_step_id, retried_from_step_id,
                from_executive_id, to_executive_id, to_agent_id,
                depth, delegation_path, instruction, status, delegated_scopes
            )
            VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10, 'queued', $11)
            RETURNING *
            """,
            tenant_id,
            step["run_id"],
            step["parent_step_id"],
            step["id"],
            step["from_executive_id"],
            step["to_executive_id"],
            step["to_agent_id"],
            step["depth"],
            step["delegation_path"],
            step["instruction"],
            step["delegated_scopes"],
        )
        await db.execute(
            """
            UPDATE exec_coordination_runs
            SET step_count = step_count + 1, status = 'running'
            WHERE tenant_id = $1 AND id = $2
            """,
            tenant_id,
            run["id"],
        )
    await log_activity(
        tenant_id,
        actor_type="user",
        actor_id=user_id,
        action="exec.step.retried",
        entity_type="coordination_step",
        entity_id=new_step["id"],
        details={"retried_from_step_id": str(step_id), "run_id": str(run["id"])},
    )
    return dict(new_step)


async def cancel_coordination_step(tenant_id: UUID, user_id: UUID, step_id: UUID) -> dict[str, Any]:
    """Cancel one coordination step and propagate cancellation to any linked open Demarly handoff."""
    await service._require_company_tenant(tenant_id)
    step = await db.fetchrow(
        "SELECT * FROM exec_coordination_steps WHERE tenant_id = $1 AND id = $2",
        tenant_id,
        step_id,
    )
    if step is None:
        raise NotFound("Coordination step not found.")
    if step["status"] in ("cancelled", "verified"):
        return dict(step)
    handoff_cancelled = False
    if step["handoff_id"] is not None:
        try:
            await handoffs_service.cancel_handoff(tenant_id, step["handoff_id"], requested_by=user_id)
            handoff_cancelled = True
        except Exception:
            handoff_cancelled = False
    updated = await db.fetchrow(
        """
        UPDATE exec_coordination_steps
        SET status = 'cancelled', completed_at = now()
        WHERE tenant_id = $1 AND id = $2
        RETURNING *
        """,
        tenant_id,
        step_id,
    )
    await log_activity(
        tenant_id,
        actor_type="user",
        actor_id=user_id,
        action="exec.step.cancelled",
        entity_type="coordination_step",
        entity_id=step_id,
        details={"handoff_cancelled": handoff_cancelled},
    )
    return {**dict(updated), "handoff_cancelled": handoff_cancelled}


async def list_audit_trail(tenant_id: UUID, *, limit: int = 100) -> list[dict[str, Any]]:
    """Return company-scoped executive, workforce, department, and autonomy audit entries."""
    await service._require_company_tenant(tenant_id)
    rows = await db.fetch(
        """
        SELECT id, actor_type, actor_id, action, entity_type, entity_id, details, created_at
        FROM activity_log
        WHERE tenant_id = $1
          AND (
              action LIKE 'exec.%' OR action LIKE 'dept.%'
              OR action LIKE 'autonomy.%' OR action LIKE 'workspace.policy.%'
          )
        ORDER BY created_at DESC
        LIMIT $2
        """,
        tenant_id,
        min(max(limit, 1), 200),
    )
    return [dict(r) for r in rows]


async def resolve_operational_alert(tenant_id: UUID, alert_id: UUID) -> dict[str, Any]:
    await service._require_company_tenant(tenant_id)
    row = await db.fetchrow(
        """
        UPDATE exec_operational_alerts
        SET resolved_at = COALESCE(resolved_at, now())
        WHERE tenant_id = $1 AND id = $2
        RETURNING *
        """,
        tenant_id,
        alert_id,
    )
    if row is None:
        raise NotFound("Alert not found.")
    return dict(row)


async def cancel_coordination_run(tenant_id: UUID, user_id: UUID, run_id: UUID) -> dict[str, Any]:
    """Cancel a coordination run and propagate cancellation to all open steps."""
    await service._require_company_tenant(tenant_id)
    async with db.transaction():
        await db.advisory_xact_lock(f"eldrion.coord.{run_id}")
        run = await db.fetchrow(
            "SELECT * FROM exec_coordination_runs WHERE tenant_id = $1 AND id = $2",
            tenant_id,
            run_id,
        )
        if run is None:
            raise NotFound("Coordination run not found.")
        if run["status"] in ("completed", "cancelled"):
            return dict(run)
        updated = await db.fetchrow(
            """
            UPDATE exec_coordination_runs
            SET status = 'cancelled', cancelled_at = now(), cancelled_by = $3
            WHERE tenant_id = $1 AND id = $2
            RETURNING *
            """,
            tenant_id,
            run_id,
            user_id,
        )
        cancelled_steps = await db.fetchval(
            """
            WITH c AS (
                UPDATE exec_coordination_steps
                SET status = 'cancelled', completed_at = now()
                WHERE tenant_id = $1 AND run_id = $2
                  AND status IN ('queued', 'delegated', 'working', 'review_required')
                RETURNING id
            ) SELECT count(*)::int FROM c
            """,
            tenant_id,
            run_id,
        )
    await log_activity(
        tenant_id,
        actor_type="user",
        actor_id=user_id,
        action="exec.coordination.cancelled",
        entity_type="coordination_run",
        entity_id=run_id,
        details={"cancelled_steps": cancelled_steps},
    )
    return {**dict(updated), "cancelled_steps": cancelled_steps}


async def execute_coordination_step(
    tenant_id: UUID,
    user_id: UUID,
    step_id: UUID,
    *,
    objective: str,
    context_text: str = "",
    prior_contributions: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """Execute one executive delegation step via the configured real LLM provider."""
    await service._require_company_tenant(tenant_id)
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
    if run["status"] == "cancelled" or step["status"] == "cancelled":
        raise Conflict("Cannot execute a cancelled step.", code="run_cancelled")

    target_exec_id = step["to_executive_id"] or step["from_executive_id"]
    execs = await service.list_executives(tenant_id, user_id)
    exec_obj = next((e for e in execs if e["id"] == target_exec_id), None)
    if exec_obj is None:
        raise NotFound("Target executive not found.")

    if int(run["tokens_used"]) >= int(run["execution_budget_tokens"]):
        raise Conflict(
            f"Run exceeded execution token budget ({run['execution_budget_tokens']}).",
            code="token_budget_exceeded",
        )

    await db.execute(
        """
        UPDATE exec_coordination_steps
        SET status = 'working', started_at = COALESCE(started_at, now())
        WHERE tenant_id = $1 AND id = $2
        """,
        tenant_id,
        step_id,
    )

    res = await llm_executor.execute_executive_call(
        tenant_id,
        exec_obj,
        step["instruction"],
        objective=objective,
        context_text=context_text,
        prior_contributions=prior_contributions,
        timeout_seconds=min(float(run["delegation_timeout_seconds"]), 60.0),
        max_retries=min(int(run["max_retries"]), 2),
    )

    total_new_tokens = (res.input_tokens or 0) + (res.output_tokens or 0)
    await db.execute(
        """
        UPDATE exec_coordination_runs
        SET tokens_used = tokens_used + $3,
            provider_calls = provider_calls + 1,
            cost_usd = cost_usd + COALESCE($4::numeric, 0),
            rate_limited_calls = rate_limited_calls + $5
        WHERE tenant_id = $1 AND id = $2
        """,
        tenant_id,
        run["id"],
        total_new_tokens,
        res.cost_usd,
        res.rate_limited_count,
    )

    if res.outcome != "ok" or res.output is None:
        mapped = "timed_out" if res.outcome == "timeout" else "failed"
        updated = await service.record_step_result(
            tenant_id,
            user_id,
            step_id,
            {
                "status": mapped,
                "position": "",
                "rationale": "",
                "evidence_refs": [],
                "assumptions": [],
                "risks": [],
                "blocking_objections": [],
                "result_summary": "",
                "error": f"[{res.outcome}] {res.error}",
            },
        )
        await db.execute(
            """
            UPDATE exec_coordination_steps
            SET model_used = $3, provider_used = $4, latency_ms = $5,
                attempt_history = $6, http_status = $7, rate_limited_count = $8,
                completed_at = now()
            WHERE tenant_id = $1 AND id = $2
            """,
            tenant_id,
            step_id,
            res.model_used,
            res.provider_used,
            res.latency_ms,
            res.raw_attempts,
            res.http_status,
            res.rate_limited_count,
        )
        await _record_alert(
            tenant_id,
            alert_kind="provider_failure",
            severity="warning",
            entity_type="coordination_step",
            entity_id=str(step_id),
            dedupe_key=f"provider_failure:{step_id}",
            title=f"{exec_obj['display_name']} execution {res.outcome}",
            details=res.error[:400],
            finding_type="risk",
            confidence="high",
            evidence_refs=[
                {"source": "llm_executor", "outcome": res.outcome, "http_status": res.http_status}
            ],
            recommended_action="Verify LLM provider configuration, credentials, or rate limits.",
            responsible_executive_id=target_exec_id,
        )
        return {**updated, "outcome": res.outcome, "error": res.error, "http_status": res.http_status}

    out = res.output
    updated = await service.record_step_result(
        tenant_id,
        user_id,
        step_id,
        {
            "status": "review_required",
            "position": out.position,
            "rationale": out.rationale,
            "evidence_refs": out.evidence_refs,
            "assumptions": out.assumptions,
            "risks": out.risks,
            "blocking_objections": out.blocking_objections,
            "estimated_cost_usd": out.estimated_cost_usd,
            "confidence": out.confidence,
            "result_summary": "; ".join(out.recommended_actions[:5]),
            "error": "",
        },
    )
    await db.execute(
        """
        UPDATE exec_coordination_steps
        SET model_used = $3, provider_used = $4, input_tokens = $5, output_tokens = $6,
            actual_cost_usd = $7, cost_source = $8, http_status = $9, rate_limited_count = $10,
            latency_ms = $11, attempt_history = $12, completed_at = now()
        WHERE tenant_id = $1 AND id = $2
        """,
        tenant_id,
        step_id,
        res.model_used,
        res.provider_used,
        res.input_tokens,
        res.output_tokens,
        res.cost_usd,
        res.cost_source,
        res.http_status,
        res.rate_limited_count,
        res.latency_ms,
        res.raw_attempts,
    )
    return {
        **updated,
        "outcome": "ok",
        "key_findings": out.key_findings,
        "recommended_actions": out.recommended_actions,
        "deliverable_markdown": out.deliverable_markdown,
        "model_used": res.model_used,
        "provider_used": res.provider_used,
        "input_tokens": res.input_tokens,
        "output_tokens": res.output_tokens,
        "actual_cost_usd": float(res.cost_usd) if res.cost_usd is not None else None,
        "cost_source": res.cost_source,
        "latency_ms": res.latency_ms,
    }


async def execute_coordination_run(
    tenant_id: UUID,
    user_id: UUID,
    run_id: UUID,
    *,
    roles: list[str],
    query: str = "",
    create_deliverable_flag: bool = True,
    deliverable_kind: str = "strategy_doc",
    propose_decision: bool = True,
) -> dict[str, Any]:
    """Execute full bounded objective-to-report workflow:
    CEO analysis -> department executive contributions -> conflict detection ->
    decision proposal (founder-locked for sensitive domains) -> persisted deliverable + CEO brief."""
    await service.ensure_executive_office(tenant_id, user_id)
    run = await db.fetchrow(
        "SELECT * FROM exec_coordination_runs WHERE tenant_id = $1 AND id = $2",
        tenant_id,
        run_id,
    )
    if run is None:
        raise NotFound("Coordination run not found.")
    if run["status"] == "cancelled":
        raise Conflict("Cannot execute a cancelled coordination run.", code="run_cancelled")

    execs_list = await service.list_executives(tenant_id, user_id)
    execs = {e["role_key"]: e for e in execs_list}
    ceo = execs["ceo"]

    # Strictly company-scoped intelligence ONLY (never leak Personal workspace!)
    bundle = await intel_service.assemble_context(
        tenant_id, query or run["objective"][:200], limit=6, include_shared=False
    )
    context_text = bundle["context_text"]
    citations = [
        {"citation_id": s.get("citation_id"), "title": s["title"], "provenance": s["provenance"]}
        for s in bundle["sources"]
    ]

    prior: list[dict[str, Any]] = []
    conflicts: list[dict[str, Any]] = []
    errors: list[str] = []
    deliverable_sections: list[str] = [f"# {run['objective']}\n"]
    step_results: list[dict[str, Any]] = []
    provider_unconfigured = False

    # Step 1: CEO delegates to each requested executive role (skip self / duplicates, respect budget).
    seen_roles: set[str] = set()
    for role in roles:
        if role == "ceo" or role in seen_roles or role not in execs:
            continue
        seen_roles.add(role)
        # Re-check cancellation before each delegation step
        cur_status = await db.fetchval(
            "SELECT status FROM exec_coordination_runs WHERE tenant_id = $1 AND id = $2",
            tenant_id,
            run_id,
        )
        if cur_status == "cancelled":
            return {"run_id": str(run_id), "status": "cancelled", "steps": step_results}

        target = execs[role]
        try:
            step = await service.add_coordination_step(
                tenant_id,
                user_id,
                run_id,
                {
                    "from_executive_id": ceo["id"],
                    "to_executive_id": target["id"],
                    "instruction": (
                        f"Evaluate objective from the {target['title']} perspective: {run['objective']}"
                    ),
                    "idempotency_key": f"auto-role-{role}",
                },
            )
        except Conflict as exc:
            errors.append(f"{role}: {exc.message}")
            break

        step_res = await execute_coordination_step(
            tenant_id,
            user_id,
            step["id"],
            objective=run["objective"],
            context_text=context_text,
            prior_contributions=prior,
        )
        step_results.append(step_res)

        if step_res.get("outcome") == "provider_unconfigured":
            provider_unconfigured = True
            errors.append(step_res.get("error", "LLM provider not configured."))
            break
        if step_res.get("outcome") != "ok":
            errors.append(f"{role}: {step_res.get('error', 'execution failed')}")
            continue

        contrib = {
            "role_key": role,
            "display_name": target["display_name"],
            "position": step_res.get("position", ""),
            "rationale": step_res.get("rationale", ""),
            "risks": step_res.get("risks", []),
            "blocking_objections": step_res.get("blocking_objections", []),
            "recommended_actions": step_res.get("recommended_actions", []),
        }
        prior.append(contrib)
        if step_res.get("blocking_objections"):
            conflicts.append(
                {
                    "role": role,
                    "position": step_res.get("position", ""),
                    "objections": step_res.get("blocking_objections", []),
                }
            )
        md = step_res.get("deliverable_markdown") or step_res.get("rationale") or ""
        deliverable_sections.append(
            f"## {target['display_name']} ({role.upper()})\n\n"
            f"**Position:** {step_res.get('position', '')}\n\n{md}\n"
        )

    final_status = "conflict_detected" if conflicts else ("escalated" if provider_unconfigured else "awaiting_founder")
    consolidation = (
        f"Coordinated {len(prior)} executive contribution(s), {len(conflicts)} conflict(s), "
        f"{len(errors)} error(s)."
    )
    await db.execute(
        """
        UPDATE exec_coordination_runs
        SET status = CASE WHEN status = 'cancelled' THEN status ELSE $3 END,
            ceo_consolidation = $4
        WHERE tenant_id = $1 AND id = $2
        """,
        tenant_id,
        run_id,
        final_status,
        consolidation,
    )

    deliverable = None
    if create_deliverable_flag and prior:
        deliverable = await create_deliverable(
            tenant_id,
            user_id,
            {
                "kind": deliverable_kind,
                "title": f"{run['objective'][:180]} — Consolidated Plan",
                "summary": consolidation,
                "body_markdown": "\n".join(deliverable_sections),
                "provenance_citations": citations,
                "author_executive_id": ceo["id"],
                "run_id": run_id,
            },
        )

    decision = None
    if propose_decision and prior:
        category = "finance" if any(c["role"] == "cfo" for c in conflicts) else "strategy"
        decision = await service.create_decision(
            tenant_id,
            user_id,
            {
                "requesting_executive_id": ceo["id"],
                "run_id": run_id,
                "category": category,
                "title": f"Founder Review: {run['objective'][:180]}",
                "summary": consolidation,
                "justification": "Synthesized from real executive contributions in bounded DAG run.",
                "evidence_refs": [c["title"] for c in citations[:10]],
                "assumptions": [],
                "expected_benefits": "",
                "risks": "; ".join(
                    r for p in prior for r in (p.get("risks") or [])[:2]
                )[:1500],
                "conflicting_positions": conflicts,
                "required_action": "Approve, reject, or request revision before execution.",
                "requires_founder_approval": True,
            },
        )

    return {
        "run_id": str(run_id),
        "status": final_status,
        "provider_unconfigured": provider_unconfigured,
        "contributions": len(prior),
        "conflicts": conflicts,
        "errors": errors,
        "deliverable_id": str(deliverable["id"]) if deliverable else None,
        "decision_id": str(decision["id"]) if decision else None,
        "steps": step_results,
    }


async def enqueue_coordination_run(
    tenant_id: UUID,
    user_id: UUID,
    run_id: UUID,
    params: dict[str, Any],
) -> dict[str, Any]:
    await service._require_company_tenant(tenant_id)
    job = await enqueue(
        RUN_OBJECTIVE_JOB,
        {
            "run_id": str(run_id),
            "user_id": str(user_id),
            "roles": params.get("roles") or ["cto", "cpo", "cmo", "cfo", "coo"],
            "query": params.get("query") or "",
            "create_deliverable": bool(params.get("create_deliverable", True)),
            "deliverable_kind": params.get("deliverable_kind") or "strategy_doc",
            "propose_decision": bool(params.get("propose_decision", True)),
        },
        tenant_id=tenant_id,
        dedupe_key=f"run-objective:{run_id}",
    )
    return {"run_id": str(run_id), "queued": True, "job_id": str(job.id)}
