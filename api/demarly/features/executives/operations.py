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
from demarly.errors import BadRequest, Conflict, NotFound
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
) -> bool:
    inserted = await db.fetchval(
        """
        INSERT INTO exec_operational_alerts (
            tenant_id, alert_kind, severity, entity_type, entity_id, dedupe_key, title, details
        )
        VALUES ($1, $2, $3, $4, $5, $6, $7, $8)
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
    )
    return inserted is not None


async def sweep_operational_alerts(tenant_id: UUID) -> dict[str, int]:
    """Scan company operations and emit deduplicated alerts for overdue/blocked/failed items."""
    await service._require_company_tenant(tenant_id)
    today = date.today()
    created = 0

    overdue_tasks = await db.fetch(
        """
        SELECT id, title, due_date FROM work_tasks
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
            )
        )

    okr_rows = await db.fetch(
        """
        SELECT id, title, status, due_date, blockers FROM dept_objectives
        WHERE tenant_id = $1 AND archived_at IS NULL
          AND (status = 'blocked' OR (status NOT IN ('achieved', 'missed') AND due_date < $2))
        LIMIT 50
        """,
        tenant_id,
        today,
    )
    for o in okr_rows:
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
            )
        )

    failed_steps = await db.fetch(
        """
        SELECT id, run_id, error, status FROM exec_coordination_steps
        WHERE tenant_id = $1 AND status IN ('failed', 'timed_out', 'escalated')
        LIMIT 50
        """,
        tenant_id,
    )
    for s in failed_steps:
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
            )
        )

    pending_aprs = await db.fetch(
        """
        SELECT id, title FROM approvals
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
            )
        )

    return {"created": created}


async def list_operational_alerts(tenant_id: UUID, *, include_resolved: bool = False) -> list[dict[str, Any]]:
    await service._require_company_tenant(tenant_id)
    rows = await db.fetch(
        """
        SELECT * FROM exec_operational_alerts
        WHERE tenant_id = $1 AND ($2::boolean OR resolved_at IS NULL)
        ORDER BY resolved_at NULLS FIRST, created_at DESC
        LIMIT 100
        """,
        tenant_id,
        include_resolved,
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
        SET tokens_used = tokens_used + $3, provider_calls = provider_calls + 1
        WHERE tenant_id = $1 AND id = $2
        """,
        tenant_id,
        run["id"],
        total_new_tokens,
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
                attempt_history = $6, completed_at = now()
            WHERE tenant_id = $1 AND id = $2
            """,
            tenant_id,
            step_id,
            res.model_used,
            res.provider_used,
            res.latency_ms,
            res.raw_attempts,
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
        )
        return {**updated, "outcome": res.outcome, "error": res.error}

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
            latency_ms = $7, attempt_history = $8, completed_at = now()
        WHERE tenant_id = $1 AND id = $2
        """,
        tenant_id,
        step_id,
        res.model_used,
        res.provider_used,
        res.input_tokens,
        res.output_tokens,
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
