"""REST routes for Eldrion Phase 1 work & planning (`/api/work/*`)."""

from __future__ import annotations

from datetime import date
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Query

from demarly.auth import Principal, current_principal

from . import service
from .schemas import (
    DailyCreate,
    DailyKind,
    DailyOut,
    DailyPatch,
    DependencyIn,
    MilestoneCreate,
    MilestoneOut,
    MilestonePatch,
    ProjectCreate,
    ProjectOut,
    ProjectPatch,
    TaskCreate,
    TaskOut,
    TaskPatch,
    WorkOverview,
)

router = APIRouter(prefix="/work", tags=["work"])
Owner = Annotated[Principal, Depends(current_principal)]


@router.get("/overview", response_model=WorkOverview)
async def overview(principal: Owner) -> WorkOverview:
    return WorkOverview(**(await service.get_overview(principal.tenant_id)))


@router.get("/projects", response_model=list[ProjectOut])
async def list_projects(principal: Owner) -> list[ProjectOut]:
    return [ProjectOut(**r) for r in await service.list_projects(principal.tenant_id)]


@router.post("/projects", response_model=ProjectOut, status_code=201)
async def create_project(body: ProjectCreate, principal: Owner) -> ProjectOut:
    return ProjectOut(**(await service.create_project(principal.tenant_id, principal.user_id, body.model_dump())))


@router.get("/projects/{project_id}", response_model=ProjectOut)
async def get_project(project_id: UUID, principal: Owner) -> ProjectOut:
    return ProjectOut(**(await service.get_project(principal.tenant_id, project_id)))


@router.patch("/projects/{project_id}", response_model=ProjectOut)
async def update_project(project_id: UUID, body: ProjectPatch, principal: Owner) -> ProjectOut:
    patch = body.model_dump(exclude_unset=True)
    return ProjectOut(**(await service.update_project(principal.tenant_id, principal.user_id, project_id, patch)))


@router.delete("/projects/{project_id}", status_code=204)
async def delete_project(project_id: UUID, principal: Owner) -> None:
    await service.delete_project(principal.tenant_id, principal.user_id, project_id)


@router.get("/projects/{project_id}/milestones", response_model=list[MilestoneOut])
async def list_milestones(project_id: UUID, principal: Owner) -> list[MilestoneOut]:
    return [MilestoneOut(**r) for r in await service.list_milestones(principal.tenant_id, project_id)]


@router.post("/projects/{project_id}/milestones", response_model=MilestoneOut, status_code=201)
async def create_milestone(project_id: UUID, body: MilestoneCreate, principal: Owner) -> MilestoneOut:
    return MilestoneOut(**(await service.create_milestone(principal.tenant_id, project_id, body.model_dump())))


@router.patch("/milestones/{milestone_id}", response_model=MilestoneOut)
async def update_milestone(milestone_id: UUID, body: MilestonePatch, principal: Owner) -> MilestoneOut:
    return MilestoneOut(
        **(await service.update_milestone(principal.tenant_id, milestone_id, body.model_dump(exclude_unset=True)))
    )


@router.delete("/milestones/{milestone_id}", status_code=204)
async def delete_milestone(milestone_id: UUID, principal: Owner) -> None:
    await service.delete_milestone(principal.tenant_id, milestone_id)


@router.get("/tasks", response_model=list[TaskOut])
async def list_tasks(principal: Owner, project_id: UUID | None = Query(None)) -> list[TaskOut]:
    return [TaskOut(**r) for r in await service.list_tasks(principal.tenant_id, project_id=project_id)]


@router.post("/tasks", response_model=TaskOut, status_code=201)
async def create_task(body: TaskCreate, principal: Owner) -> TaskOut:
    return TaskOut(**(await service.create_task(principal.tenant_id, principal.user_id, body.model_dump())))


@router.patch("/tasks/{task_id}", response_model=TaskOut)
async def update_task(task_id: UUID, body: TaskPatch, principal: Owner) -> TaskOut:
    patch = body.model_dump(exclude_unset=True)
    return TaskOut(**(await service.update_task(principal.tenant_id, principal.user_id, task_id, patch)))


@router.delete("/tasks/{task_id}", status_code=204)
async def delete_task(task_id: UUID, principal: Owner) -> None:
    await service.delete_task(principal.tenant_id, task_id)


@router.post("/tasks/{task_id}/dependencies", status_code=204)
async def add_dependency(task_id: UUID, body: DependencyIn, principal: Owner) -> None:
    await service.add_dependency(principal.tenant_id, task_id, body.depends_on_task_id)


@router.delete("/tasks/{task_id}/dependencies/{depends_on_task_id}", status_code=204)
async def remove_dependency(task_id: UUID, depends_on_task_id: UUID, principal: Owner) -> None:
    await service.remove_dependency(principal.tenant_id, task_id, depends_on_task_id)


@router.get("/daily", response_model=list[DailyOut])
async def list_daily(
    principal: Owner,
    item_kind: DailyKind | None = Query(None),
    day_date: date | None = Query(None),
) -> list[DailyOut]:
    rows = await service.list_daily(principal.tenant_id, item_kind=item_kind, day_date=day_date)
    return [DailyOut(**r) for r in rows]


@router.post("/daily", response_model=DailyOut, status_code=201)
async def create_daily(body: DailyCreate, principal: Owner) -> DailyOut:
    return DailyOut(**(await service.create_daily(principal.tenant_id, body.model_dump())))


@router.patch("/daily/{item_id}", response_model=DailyOut)
async def update_daily(item_id: UUID, body: DailyPatch, principal: Owner) -> DailyOut:
    return DailyOut(**(await service.update_daily(principal.tenant_id, item_id, body.model_dump(exclude_unset=True))))


@router.delete("/daily/{item_id}", status_code=204)
async def delete_daily(item_id: UUID, principal: Owner) -> None:
    await service.delete_daily(principal.tenant_id, item_id)
