"""CEO-led company-wide operational picture and daily/weekly executive reports (Phase 5C).

Synthesizes strictly company-scoped database facts across executives, departments, OKRs,
projects, milestones, tasks, workforce handoffs, proactive findings, deliverables, and
pending founder decisions. Never mixes Personal workspace data and never fabricates metrics.
"""

from __future__ import annotations

from datetime import UTC, date, datetime, timedelta
from typing import Any
from uuid import UUID

from demarly import db
from demarly.errors import NotFound
from demarly.features.intelligence import service as intel_service
from demarly.ids import new_public_id

from . import operations, service


async def build_operational_picture(tenant_id: UUID, user_id: UUID | None = None) -> dict[str, Any]:
    """Assemble live CEO company-wide operational picture strictly from company tenant rows."""
    await service.ensure_executive_office(tenant_id, user_id)
    today = date.today()
    soon = today + timedelta(days=14)

    executives = await service.list_executives(tenant_id, user_id)
    departments = await service.list_departments(tenant_id, user_id)
    objectives = await service.list_objectives(tenant_id)
    workforce = await operations.list_workforce(tenant_id)
    alerts = await operations.list_operational_alerts(tenant_id)
    dc = await service.list_decision_center(tenant_id)
    deliverables = await operations.list_deliverables(tenant_id)

    projects = await db.fetch(
        """
        SELECT p.id, p.public_id, p.title, p.kind, p.status, p.priority, p.target_date,
               (SELECT count(*) FROM work_tasks t
                WHERE t.tenant_id = p.tenant_id AND t.project_id = p.id)::int AS task_total,
               (SELECT count(*) FROM work_tasks t
                WHERE t.tenant_id = p.tenant_id AND t.project_id = p.id AND t.status = 'done')::int AS task_done
        FROM work_projects p
        WHERE p.tenant_id = $1 AND p.status IN ('planned', 'active', 'paused')
        ORDER BY CASE p.priority WHEN 'critical' THEN 0 WHEN 'high' THEN 1 WHEN 'medium' THEN 2 ELSE 3 END,
                 p.target_date NULLS LAST, p.updated_at DESC
        LIMIT 25
        """,
        tenant_id,
    )
    overdue_tasks = await db.fetch(
        """
        SELECT t.id, t.public_id, t.title, t.status, t.priority, t.due_date,
               t.owner_executive_id, t.assigned_agent_id, e.role_key AS owner_role
        FROM work_tasks t
        LEFT JOIN exec_executives e ON e.tenant_id = t.tenant_id AND e.id = t.owner_executive_id
        WHERE t.tenant_id = $1 AND t.status NOT IN ('done', 'cancelled')
          AND t.due_date IS NOT NULL AND t.due_date < $2
        ORDER BY t.due_date ASC
        LIMIT 20
        """,
        tenant_id,
        today,
    )
    unassigned_tasks = int(
        await db.fetchval(
            """
            SELECT count(*)::int FROM work_tasks
            WHERE tenant_id = $1 AND status NOT IN ('done', 'cancelled')
              AND owner_user_id IS NULL AND owner_executive_id IS NULL
              AND assigned_agent_id IS NULL AND handoff_id IS NULL
            """,
            tenant_id,
        )
    )
    upcoming_deadlines = await db.fetch(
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
        ORDER BY due_date ASC
        LIMIT 15
        """,
        tenant_id,
        today,
        soon,
    )

    overdue_okrs = [o for o in objectives if o.get("is_overdue")]
    blocked_okrs = [o for o in objectives if o["status"] == "blocked"]
    at_risk_okrs = [o for o in objectives if o["status"] == "at_risk"]
    cross_dept_deps = [
        {
            "objective_id": str(o["id"]),
            "department": o["department_name"],
            "title": o["title"],
            "dependencies_note": o["dependencies_note"],
        }
        for o in objectives
        if (o.get("dependencies_note") or "").strip()
    ]
    open_handoffs = sum(int(a["open_handoffs"]) for a in workforce)
    critical_alerts = [a for a in alerts if a["severity"] == "critical"]

    return {
        "as_of": datetime.now(UTC).isoformat(),
        "company_health": {
            "active_projects": sum(1 for p in projects if p["status"] == "active"),
            "delayed_projects": sum(
                1 for p in projects if p["status"] == "active" and p["target_date"] and p["target_date"] < today
            ),
            "overdue_tasks": len(overdue_tasks),
            "unassigned_tasks": unassigned_tasks,
            "active_okrs": sum(1 for o in objectives if o["status"] == "active"),
            "overdue_okrs": len(overdue_okrs),
            "blocked_okrs": len(blocked_okrs),
            "at_risk_okrs": len(at_risk_okrs),
            "workforce_agents": len(workforce),
            "open_handoffs": open_handoffs,
            "open_findings": len(alerts),
            "critical_findings": len(critical_alerts),
            "pending_founder_decisions": dc["pending_total"],
            "deliverables_in_review": sum(1 for d in deliverables if d["status"] in ("draft", "in_review")),
        },
        "council": [
            {
                "id": str(e["id"]),
                "role_key": e["role_key"],
                "title": e["title"],
                "display_name": e["display_name"],
                "department_name": e.get("department_name"),
                "autonomy_level": (e.get("active_revision") or {}).get("autonomy_level", 1),
                "model": (e.get("active_revision") or {}).get("model_name")
                or (e.get("active_revision") or {}).get("model_profile_ref"),
            }
            for e in executives
        ],
        "departments": departments,
        "priorities": [
            {
                "id": str(o["id"]),
                "title": o["title"],
                "department_name": o["department_name"],
                "status": o["status"],
                "progress_pct": o["progress_pct"],
                "due_date": str(o["due_date"]) if o["due_date"] else None,
                "is_overdue": o["is_overdue"],
            }
            for o in objectives[:12]
        ],
        "projects": [dict(p) for p in projects],
        "overdue_tasks": [dict(t) for t in overdue_tasks],
        "cross_department_dependencies": cross_dept_deps,
        "upcoming_deadlines": [dict(d) for d in upcoming_deadlines],
        "findings_summary": alerts[:10],
        "deliverables_recent": deliverables[:8],
        "pending_decisions_count": dc["pending_total"],
    }


async def generate_ceo_report(
    tenant_id: UUID,
    user_id: UUID,
    *,
    kind: str = "daily_brief",
    period: str | None = None,
    query: str = "company priorities risks blockers",
) -> dict[str, Any]:
    """Generate a grounded CEO daily, weekly, or consolidation report from real tenant facts."""
    await service.ensure_executive_office(tenant_id, user_id)
    if kind not in ("daily_brief", "weekly_brief", "ceo_consolidation"):
        kind = "daily_brief"
    now = datetime.now(UTC)
    if not period:
        period = now.strftime("%Y-W%V") if kind == "weekly_brief" else now.strftime("%Y-%m-%d")

    ceo = await db.fetchrow(
        "SELECT id, display_name FROM exec_executives WHERE tenant_id = $1 AND role_key = 'ceo'",
        tenant_id,
    )
    if ceo is None:
        raise NotFound("CEO executive not found.")
    dept = await db.fetchrow(
        "SELECT id FROM dept_departments WHERE tenant_id = $1 AND owner_executive_id = $2 LIMIT 1",
        tenant_id,
        ceo["id"],
    )

    picture = await build_operational_picture(tenant_id, user_id)
    h = picture["company_health"]

    # Strictly company-only context (never leak Personal workspace!)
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
    recommendations = [
        {"finding": a["title"], "action": a.get("recommended_action", ""), "severity": a["severity"]}
        for a in picture["findings_summary"][:8]
        if a.get("recommended_action")
    ]
    approved = await db.fetch(
        """
        SELECT public_id, title, category FROM exec_decisions
        WHERE tenant_id = $1 AND status = 'approved'
        ORDER BY decided_at DESC LIMIT 5
        """,
        tenant_id,
    )
    risks_blockers = [
        {"title": p["title"], "department": p["department_name"], "status": p["status"], "overdue": p["is_overdue"]}
        for p in picture["priorities"]
        if p["status"] in ("blocked", "at_risk") or p["is_overdue"]
    ]
    summary = (
        f"AI CEO {kind.replace('_', ' ')} ({period}): "
        f"{h['active_projects']} active project(s) ({h['delayed_projects']} delayed), "
        f"{h['overdue_tasks']} overdue task(s), {h['unassigned_tasks']} unassigned, "
        f"{h['blocked_okrs']} blocked / {h['overdue_okrs']} overdue OKR(s), "
        f"{h['workforce_agents']} agent(s) ({h['open_handoffs']} open handoff(s)), "
        f"{h['critical_findings']} critical finding(s), {h['pending_founder_decisions']} pending founder decision(s)."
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
        ceo["id"],
        dept["id"] if dept else None,
        period,
        kind,
        f"AI CEO — {period} {kind.replace('_', ' ').title()}",
        summary,
        verified_facts,
        user_inputs,
        [],
        recommendations,
        [{"public_id": a["public_id"], "title": a["title"], "category": a["category"]} for a in approved],
        risks_blockers,
        bundle["context_text"],
    )
    return {**dict(row), "health": h}
