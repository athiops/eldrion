"""Background job handlers and recurring operational monitors for Eldrion Phase 4.

Auto-discovered by `demarly.main` on startup; runs inside Demarly's existing Postgres job queue.
"""

from __future__ import annotations

from datetime import UTC, datetime
from uuid import UUID

from demarly import db
from demarly.jobs import Job, job_handler, recurring

from . import operations, service


@job_handler(operations.RUN_OBJECTIVE_JOB, max_attempts=2, timeout=300, backoff=5.0, backoff_max=30.0)
async def run_objective_job(job: Job) -> None:
    payload = job.payload
    await operations.execute_coordination_run(
        job.tenant_id,
        UUID(payload["user_id"]),
        UUID(payload["run_id"]),
        roles=list(payload.get("roles") or ["cto", "cpo", "cmo", "cfo", "coo"]),
        query=str(payload.get("query") or ""),
        create_deliverable_flag=bool(payload.get("create_deliverable", True)),
        deliverable_kind=str(payload.get("deliverable_kind") or "strategy_doc"),
        propose_decision=bool(payload.get("propose_decision", True)),
    )


@recurring("executives.monitor_operations", every=300, timeout=120)
async def monitor_operations() -> None:
    """Sweep all company tenants for overdue tasks, blocked/overdue OKRs, failed steps & approvals."""
    tenants = await db.fetch("SELECT id FROM tenants WHERE kind = 'company'")
    for row in tenants:
        await operations.sweep_operational_alerts(row["id"])


@recurring("executives.daily_summary", every=86400, timeout=180)
async def daily_summary() -> None:
    """Generate a daily CEO company-scoped summary report for each company tenant."""
    period = datetime.now(UTC).strftime("%Y-%m-%d")
    tenants = await db.fetch("SELECT id, owner_user_id FROM tenants WHERE kind = 'company'")
    for t in tenants:
        ceo_id = await db.fetchval(
            "SELECT id FROM exec_executives WHERE tenant_id = $1 AND role_key = 'ceo'",
            t["id"],
        )
        if ceo_id is None:
            continue
        exists = await db.fetchval(
            """
            SELECT 1 FROM exec_reports
            WHERE tenant_id = $1 AND executive_id = $2 AND period = $3 AND kind = 'ceo_consolidation'
            """,
            t["id"],
            ceo_id,
            period,
        )
        if exists:
            continue
        await service.generate_report(
            t["id"],
            t["owner_user_id"],
            executive_id=ceo_id,
            period=period,
            kind="ceo_consolidation",
            query="company priorities risks blockers",
        )
