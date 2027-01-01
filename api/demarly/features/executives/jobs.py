"""Background job handlers and recurring operational monitors for Eldrion Phase 4.

Auto-discovered by `demarly.main` on startup; runs inside Demarly's existing Postgres job queue.
"""

from __future__ import annotations

from datetime import UTC, datetime
from uuid import UUID

from demarly import db
from demarly.jobs import Job, job_handler, recurring

from . import ceo_ops, operations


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
    """Sweep all company tenants for proactive intelligence findings."""
    tenants = await db.fetch("SELECT id FROM tenants WHERE kind = 'company'")
    for row in tenants:
        await operations.sweep_operational_alerts(row["id"])


@recurring("executives.daily_summary", every=86400, timeout=180)
async def daily_summary() -> None:
    """Generate a daily CEO company-scoped summary report for each company tenant."""
    period = datetime.now(UTC).strftime("%Y-%m-%d")
    tenants = await db.fetch("SELECT id, owner_user_id FROM tenants WHERE kind = 'company'")
    for t in tenants:
        exists = await db.fetchval(
            """
            SELECT 1 FROM exec_reports
            WHERE tenant_id = $1 AND period = $2 AND kind IN ('daily_brief', 'ceo_consolidation')
            """,
            t["id"],
            period,
        )
        if exists:
            continue
        await ceo_ops.generate_ceo_report(
            t["id"],
            t["owner_user_id"],
            kind="daily_brief",
            period=period,
            query="company priorities risks blockers",
        )


@recurring("executives.weekly_summary", every=604800, timeout=180)
async def weekly_summary() -> None:
    """Generate a weekly CEO company-scoped executive briefing for each company tenant."""
    period = datetime.now(UTC).strftime("%Y-W%V")
    tenants = await db.fetch("SELECT id, owner_user_id FROM tenants WHERE kind = 'company'")
    for t in tenants:
        exists = await db.fetchval(
            "SELECT 1 FROM exec_reports WHERE tenant_id = $1 AND period = $2 AND kind = 'weekly_brief'",
            t["id"],
            period,
        )
        if exists:
            continue
        await ceo_ops.generate_ceo_report(
            t["id"],
            t["owner_user_id"],
            kind="weekly_brief",
            period=period,
            query="weekly okr progress project delays risks deliverables",
        )
