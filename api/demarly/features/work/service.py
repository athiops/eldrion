"""Tenant-scoped SQL services for Eldrion Phase 1 work & planning."""

from __future__ import annotations

from datetime import date
from typing import Any
from urllib.parse import urlsplit
from uuid import UUID

from asyncpg import ForeignKeyViolationError

from demarly import db
from demarly.activity import log_activity
from demarly.errors import BadRequest, Conflict, NotFound
from demarly.ids import new_public_id


def _clean_source_url(url: str | None) -> str | None:
    if not url:
        return None
    val = url.strip()
    if not val:
        return None
    parsed = urlsplit(val)
    if parsed.scheme not in {"http", "https"} or not parsed.hostname:
        raise BadRequest("Source URL must start with http:// or https://.")
    return val


async def get_overview(tenant_id: UUID) -> dict[str, int]:
    return {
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
        "blocked_tasks": int(
            await db.fetchval(
                "SELECT count(*) FROM work_tasks WHERE tenant_id = $1 AND status = 'blocked'",
                tenant_id,
            )
        ),
        "overdue_tasks": int(
            await db.fetchval(
                """
                SELECT count(*) FROM work_tasks
                WHERE tenant_id = $1 AND status NOT IN ('done', 'cancelled') AND due_date < CURRENT_DATE
                """,
                tenant_id,
            )
        ),
        "focus_today_open": int(
            await db.fetchval(
                """
                SELECT count(*) FROM work_daily_items
                WHERE tenant_id = $1 AND item_kind IN ('focus', 'reminder')
                  AND day_date = CURRENT_DATE AND completed_at IS NULL
                """,
                tenant_id,
            )
        ),
        "learning_items": int(
            await db.fetchval(
                "SELECT count(*) FROM work_daily_items WHERE tenant_id = $1 AND item_kind = 'learning'",
                tenant_id,
            )
        ),
        "research_items": int(
            await db.fetchval(
                "SELECT count(*) FROM work_daily_items WHERE tenant_id = $1 AND item_kind = 'research'",
                tenant_id,
            )
        ),
    }


async def list_projects(tenant_id: UUID) -> list[dict[str, Any]]:
    rows = await db.fetch(
        """
        SELECT p.*,
               (SELECT count(*) FROM work_tasks t
                WHERE t.tenant_id = p.tenant_id AND t.project_id = p.id AND t.status <> 'cancelled')::int AS task_total,
               (SELECT count(*) FROM work_tasks t
                WHERE t.tenant_id = p.tenant_id AND t.project_id = p.id AND t.status = 'done')::int AS task_done
        FROM work_projects p
        WHERE p.tenant_id = $1 AND p.status <> 'archived'
        ORDER BY p.updated_at DESC, p.created_at DESC
        """,
        tenant_id,
    )
    return [dict(r) for r in rows]


async def get_project(tenant_id: UUID, project_id: UUID) -> dict[str, Any]:
    row = await db.fetchrow(
        """
        SELECT p.*,
               (SELECT count(*) FROM work_tasks t
                WHERE t.tenant_id = p.tenant_id AND t.project_id = p.id AND t.status <> 'cancelled')::int AS task_total,
               (SELECT count(*) FROM work_tasks t
                WHERE t.tenant_id = p.tenant_id AND t.project_id = p.id AND t.status = 'done')::int AS task_done
        FROM work_projects p
        WHERE p.tenant_id = $1 AND p.id = $2
        """,
        tenant_id,
        project_id,
    )
    if row is None:
        raise NotFound("Project not found.")
    return dict(row)


async def create_project(tenant_id: UUID, user_id: UUID, data: dict[str, Any]) -> dict[str, Any]:
    row = await db.fetchrow(
        """
        INSERT INTO work_projects (
            tenant_id, public_id, title, summary, kind, status, priority, owner_user_id, target_date
        )
        VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9)
        RETURNING *
        """,
        tenant_id,
        new_public_id("prj"),
        data["title"].strip(),
        data["summary"],
        data["kind"],
        data["status"],
        data["priority"],
        user_id,
        data.get("target_date"),
    )
    await log_activity(
        tenant_id,
        actor_type="user",
        actor_id=user_id,
        action="work.project.created",
        entity_type="project",
        entity_id=row["id"],
        details={"title": row["title"], "kind": row["kind"]},
    )
    return {**dict(row), "task_total": 0, "task_done": 0}


async def update_project(tenant_id: UUID, user_id: UUID, project_id: UUID, patch: dict[str, Any]) -> dict[str, Any]:
    if not patch:
        return await get_project(tenant_id, project_id)
    allowed = ("title", "summary", "kind", "status", "priority", "target_date")
    sets, args = [], [tenant_id, project_id]
    for col in allowed:
        if col in patch:
            args.append(patch[col].strip() if col == "title" and patch[col] is not None else patch[col])
            sets.append(f"{col} = ${len(args)}")
    if not sets:
        return await get_project(tenant_id, project_id)
    row = await db.fetchrow(
        f"UPDATE work_projects SET {', '.join(sets)} WHERE tenant_id = $1 AND id = $2 RETURNING id",
        *args,
    )
    if row is None:
        raise NotFound("Project not found.")
    await log_activity(
        tenant_id,
        actor_type="user",
        actor_id=user_id,
        action="work.project.updated",
        entity_type="project",
        entity_id=project_id,
        details={k: str(v) if isinstance(v, date) else v for k, v in patch.items()},
    )
    return await get_project(tenant_id, project_id)


async def delete_project(tenant_id: UUID, user_id: UUID, project_id: UUID) -> None:
    count = await db.execute_count("DELETE FROM work_projects WHERE tenant_id = $1 AND id = $2", tenant_id, project_id)
    if count == 0:
        raise NotFound("Project not found.")
    await log_activity(
        tenant_id,
        actor_type="user",
        actor_id=user_id,
        action="work.project.deleted",
        entity_type="project",
        entity_id=project_id,
    )


async def list_milestones(tenant_id: UUID, project_id: UUID) -> list[dict[str, Any]]:
    await get_project(tenant_id, project_id)
    rows = await db.fetch(
        "SELECT * FROM work_milestones WHERE tenant_id = $1 AND project_id = $2 ORDER BY position, created_at",
        tenant_id,
        project_id,
    )
    return [dict(r) for r in rows]


async def create_milestone(tenant_id: UUID, project_id: UUID, data: dict[str, Any]) -> dict[str, Any]:
    await get_project(tenant_id, project_id)
    row = await db.fetchrow(
        """
        INSERT INTO work_milestones (tenant_id, project_id, title, due_date, position)
        VALUES ($1, $2, $3, $4, $5)
        RETURNING *
        """,
        tenant_id,
        project_id,
        data["title"].strip(),
        data.get("due_date"),
        data.get("position", 0),
    )
    return dict(row)


async def update_milestone(tenant_id: UUID, milestone_id: UUID, patch: dict[str, Any]) -> dict[str, Any]:
    allowed = ("title", "status", "due_date", "position")
    sets, args = [], [tenant_id, milestone_id]
    for col in allowed:
        if col in patch:
            args.append(patch[col].strip() if col == "title" and patch[col] is not None else patch[col])
            sets.append(f"{col} = ${len(args)}")
    if not sets:
        row = await db.fetchrow(
            "SELECT * FROM work_milestones WHERE tenant_id = $1 AND id = $2", tenant_id, milestone_id
        )
    else:
        row = await db.fetchrow(
            f"UPDATE work_milestones SET {', '.join(sets)} WHERE tenant_id = $1 AND id = $2 RETURNING *",
            *args,
        )
    if row is None:
        raise NotFound("Milestone not found.")
    return dict(row)


async def delete_milestone(tenant_id: UUID, milestone_id: UUID) -> None:
    deleted = await db.execute_count(
        "DELETE FROM work_milestones WHERE tenant_id = $1 AND id = $2", tenant_id, milestone_id
    )
    if deleted == 0:
        raise NotFound("Milestone not found.")


async def list_tasks(tenant_id: UUID, *, project_id: UUID | None = None) -> list[dict[str, Any]]:
    rows = await db.fetch(
        """
        SELECT t.*,
               COALESCE(
                   ARRAY(SELECT d.depends_on_task_id FROM work_task_dependencies d
                         WHERE d.tenant_id = t.tenant_id AND d.task_id = t.id ORDER BY d.created_at),
                   '{}'::uuid[]
               ) AS dependency_ids
        FROM work_tasks t
        WHERE t.tenant_id = $1 AND ($2::uuid IS NULL OR t.project_id = $2)
        ORDER BY (t.status = 'done'), (t.status = 'cancelled'), t.created_at DESC
        """,
        tenant_id,
        project_id,
    )
    return [dict(r) for r in rows]


async def create_task(tenant_id: UUID, user_id: UUID, data: dict[str, Any]) -> dict[str, Any]:
    try:
        row = await db.fetchrow(
            """
            INSERT INTO work_tasks (
                tenant_id, public_id, project_id, milestone_id, handoff_id,
                owner_user_id, owner_executive_id, assigned_agent_id,
                title, description, status, priority, due_date,
                completed_at
            )
            VALUES (
                $1, $2, $3, $4, $5, $6, $7, $8, $9, $10, $11, $12, $13,
                CASE WHEN $11 = 'done' THEN now() END
            )
            RETURNING *
            """,
            tenant_id,
            new_public_id("tsk"),
            data.get("project_id"),
            data.get("milestone_id"),
            data.get("handoff_id"),
            data.get("owner_user_id"),
            data.get("owner_executive_id"),
            data.get("assigned_agent_id"),
            data["title"].strip(),
            data["description"],
            data["status"],
            data["priority"],
            data.get("due_date"),
        )
    except ForeignKeyViolationError as exc:
        raise BadRequest(
            "Referenced project, milestone, handoff, executive, or agent does not exist in this workspace."
        ) from exc
    await log_activity(
        tenant_id,
        actor_type="user",
        actor_id=user_id,
        action="work.task.created",
        entity_type="task",
        entity_id=row["id"],
        details={"title": row["title"]},
    )
    return {**dict(row), "dependency_ids": []}


async def update_task(tenant_id: UUID, user_id: UUID, task_id: UUID, patch: dict[str, Any]) -> dict[str, Any]:
    allowed = (
        "title", "description", "project_id", "milestone_id", "handoff_id",
        "owner_user_id", "owner_executive_id", "assigned_agent_id",
        "status", "priority", "due_date",
    )
    sets, args = [], [tenant_id, task_id]
    for col in allowed:
        if col in patch:
            args.append(patch[col].strip() if col == "title" and patch[col] is not None else patch[col])
            sets.append(f"{col} = ${len(args)}")
    if "status" in patch:
        sets.append(
            "completed_at = COALESCE(completed_at, now())"
            if patch["status"] == "done"
            else "completed_at = NULL"
        )
    if not sets:
        row = await db.fetchrow("SELECT * FROM work_tasks WHERE tenant_id = $1 AND id = $2", tenant_id, task_id)
    else:
        try:
            row = await db.fetchrow(
                f"UPDATE work_tasks SET {', '.join(sets)} WHERE tenant_id = $1 AND id = $2 RETURNING *",
                *args,
            )
        except ForeignKeyViolationError as exc:
            raise BadRequest("Referenced project, milestone, or handoff does not exist in this workspace.") from exc
    if row is None:
        raise NotFound("Task not found.")
    deps = await db.fetch(
        "SELECT depends_on_task_id FROM work_task_dependencies WHERE tenant_id = $1 AND task_id = $2",
        tenant_id,
        task_id,
    )
    return {**dict(row), "dependency_ids": [d["depends_on_task_id"] for d in deps]}


async def delete_task(tenant_id: UUID, task_id: UUID) -> None:
    if await db.execute_count("DELETE FROM work_tasks WHERE tenant_id = $1 AND id = $2", tenant_id, task_id) == 0:
        raise NotFound("Task not found.")


async def add_dependency(tenant_id: UUID, task_id: UUID, depends_on_id: UUID) -> None:
    if task_id == depends_on_id:
        raise Conflict("A task cannot depend on itself.", code="circular_dependency")
    async with db.transaction():
        await db.advisory_xact_lock(f"work.deps:{tenant_id}")
        # Check if `task_id` is already reachable from `depends_on_id` (would create a cycle).
        creates_cycle = await db.fetchval(
            """
            WITH RECURSIVE chain(node) AS (
                SELECT depends_on_task_id FROM work_task_dependencies
                WHERE tenant_id = $1 AND task_id = $2
                UNION
                SELECT d.depends_on_task_id FROM work_task_dependencies d
                JOIN chain c ON d.task_id = c.node
                WHERE d.tenant_id = $1
            )
            SELECT EXISTS (SELECT 1 FROM chain WHERE node = $3)
            """,
            tenant_id,
            depends_on_id,
            task_id,
        )
        if creates_cycle:
            raise Conflict("Adding this dependency would create a circular dependency.", code="circular_dependency")
        try:
            await db.execute(
                """
                INSERT INTO work_task_dependencies (tenant_id, task_id, depends_on_task_id)
                VALUES ($1, $2, $3)
                ON CONFLICT DO NOTHING
                """,
                tenant_id,
                task_id,
                depends_on_id,
            )
        except ForeignKeyViolationError as exc:
            raise NotFound("Task not found in this workspace.") from exc


async def remove_dependency(tenant_id: UUID, task_id: UUID, depends_on_id: UUID) -> None:
    await db.execute(
        "DELETE FROM work_task_dependencies WHERE tenant_id = $1 AND task_id = $2 AND depends_on_task_id = $3",
        tenant_id,
        task_id,
        depends_on_id,
    )


async def list_daily(
    tenant_id: UUID, *, item_kind: str | None = None, day_date: date | None = None
) -> list[dict[str, Any]]:
    rows = await db.fetch(
        """
        SELECT * FROM work_daily_items
        WHERE tenant_id = $1
          AND ($2::text IS NULL OR item_kind = $2)
          AND ($3::date IS NULL OR day_date = $3)
        ORDER BY (completed_at IS NOT NULL), day_date DESC, created_at DESC
        """,
        tenant_id,
        item_kind,
        day_date,
    )
    return [dict(r) for r in rows]


async def create_daily(tenant_id: UUID, data: dict[str, Any]) -> dict[str, Any]:
    url = _clean_source_url(data.get("source_url"))
    try:
        row = await db.fetchrow(
            """
            INSERT INTO work_daily_items (tenant_id, day_date, item_kind, title, notes, source_url, task_id)
            VALUES ($1, COALESCE($2::date, CURRENT_DATE), $3, $4, $5, $6, $7)
            RETURNING *
            """,
            tenant_id,
            data.get("day_date"),
            data["item_kind"],
            data["title"].strip(),
            data["notes"],
            url,
            data.get("task_id"),
        )
    except ForeignKeyViolationError as exc:
        raise BadRequest("Referenced task does not exist in this workspace.") from exc
    return dict(row)


async def update_daily(tenant_id: UUID, item_id: UUID, patch: dict[str, Any]) -> dict[str, Any]:
    sets, args = [], [tenant_id, item_id]
    if "title" in patch and patch["title"] is not None:
        args.append(patch["title"].strip())
        sets.append(f"title = ${len(args)}")
    if "notes" in patch and patch["notes"] is not None:
        args.append(patch["notes"])
        sets.append(f"notes = ${len(args)}")
    if "source_url" in patch:
        args.append(_clean_source_url(patch["source_url"]))
        sets.append(f"source_url = ${len(args)}")
    if "completed" in patch and patch["completed"] is not None:
        sets.append("completed_at = COALESCE(completed_at, now())" if patch["completed"] else "completed_at = NULL")
    if not sets:
        row = await db.fetchrow("SELECT * FROM work_daily_items WHERE tenant_id = $1 AND id = $2", tenant_id, item_id)
    else:
        row = await db.fetchrow(
            f"UPDATE work_daily_items SET {', '.join(sets)} WHERE tenant_id = $1 AND id = $2 RETURNING *",
            *args,
        )
    if row is None:
        raise NotFound("Item not found.")
    return dict(row)


async def delete_daily(tenant_id: UUID, item_id: UUID) -> None:
    if await db.execute_count("DELETE FROM work_daily_items WHERE tenant_id = $1 AND id = $2", tenant_id, item_id) == 0:
        raise NotFound("Item not found.")
