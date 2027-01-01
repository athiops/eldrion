"""Pydantic schemas for Eldrion Phase 1 work & planning."""

from __future__ import annotations

from datetime import date, datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, Field

ProjectKind = Literal["project", "product", "initiative", "research"]
ProjectStatus = Literal["planned", "active", "paused", "completed", "archived"]
Priority = Literal["low", "medium", "high", "critical"]
TaskStatus = Literal["todo", "in_progress", "blocked", "review", "done", "cancelled"]
MilestoneStatus = Literal["open", "completed", "cancelled"]
DailyKind = Literal["focus", "reminder", "note", "research", "learning"]


class WorkOverview(BaseModel):
    active_projects: int
    open_tasks: int
    blocked_tasks: int
    overdue_tasks: int
    focus_today_open: int
    learning_items: int
    research_items: int


class ProjectCreate(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    summary: str = Field(default="", max_length=4000)
    kind: ProjectKind = "project"
    status: ProjectStatus = "active"
    priority: Priority = "medium"
    target_date: date | None = None


class ProjectPatch(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=200)
    summary: str | None = Field(default=None, max_length=4000)
    kind: ProjectKind | None = None
    status: ProjectStatus | None = None
    priority: Priority | None = None
    target_date: date | None = None


class ProjectOut(BaseModel):
    id: UUID
    public_id: str
    title: str
    summary: str
    kind: ProjectKind
    status: ProjectStatus
    priority: Priority
    target_date: date | None
    task_total: int = 0
    task_done: int = 0
    created_at: datetime
    updated_at: datetime


class MilestoneCreate(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    due_date: date | None = None
    position: int = 0


class MilestonePatch(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=200)
    status: MilestoneStatus | None = None
    due_date: date | None = None
    position: int | None = None


class MilestoneOut(BaseModel):
    id: UUID
    project_id: UUID
    title: str
    status: MilestoneStatus
    due_date: date | None
    position: int
    created_at: datetime
    updated_at: datetime


class TaskCreate(BaseModel):
    title: str = Field(min_length=1, max_length=240)
    description: str = Field(default="", max_length=8000)
    project_id: UUID | None = None
    milestone_id: UUID | None = None
    handoff_id: UUID | None = None
    owner_user_id: UUID | None = None
    owner_executive_id: UUID | None = None
    assigned_agent_id: UUID | None = None
    status: TaskStatus = "todo"
    priority: Priority = "medium"
    due_date: date | None = None


class TaskPatch(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=240)
    description: str | None = Field(default=None, max_length=8000)
    project_id: UUID | None = None
    milestone_id: UUID | None = None
    handoff_id: UUID | None = None
    owner_user_id: UUID | None = None
    owner_executive_id: UUID | None = None
    assigned_agent_id: UUID | None = None
    status: TaskStatus | None = None
    priority: Priority | None = None
    due_date: date | None = None


class TaskOut(BaseModel):
    id: UUID
    public_id: str
    project_id: UUID | None
    milestone_id: UUID | None
    handoff_id: UUID | None
    owner_user_id: UUID | None = None
    owner_executive_id: UUID | None = None
    assigned_agent_id: UUID | None = None
    title: str
    description: str
    status: TaskStatus
    priority: Priority
    due_date: date | None
    completed_at: datetime | None
    dependency_ids: list[UUID] = Field(default_factory=list)
    created_at: datetime
    updated_at: datetime


class DependencyIn(BaseModel):
    depends_on_task_id: UUID


class DailyCreate(BaseModel):
    title: str = Field(min_length=1, max_length=240)
    item_kind: DailyKind = "focus"
    day_date: date | None = None
    notes: str = Field(default="", max_length=4000)
    source_url: str | None = Field(default=None, max_length=1000)
    task_id: UUID | None = None


class DailyPatch(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=240)
    notes: str | None = Field(default=None, max_length=4000)
    source_url: str | None = Field(default=None, max_length=1000)
    completed: bool | None = None


class DailyOut(BaseModel):
    id: UUID
    day_date: date
    item_kind: DailyKind
    title: str
    notes: str
    source_url: str | None
    task_id: UUID | None
    completed_at: datetime | None
    created_at: datetime
    updated_at: datetime
