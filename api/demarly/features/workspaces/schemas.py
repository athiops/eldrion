"""Pydantic models for Eldrion workspaces, RBAC, policies, and federated Command summary."""

from __future__ import annotations

from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, Field

WorkspaceKind = Literal["personal", "company"]


class WorkspaceCounts(BaseModel):
    agents: int
    threads: int
    kb_pages: int
    pending_approvals: int
    members: int
    policies: int
    locked_policies: int
    active_projects: int = 0
    open_tasks: int = 0


class WorkspaceSummary(BaseModel):
    id: UUID
    organization_id: UUID | None
    organization_name: str
    kind: WorkspaceKind
    name: str
    slug: str | None
    timezone: str
    role_key: str
    role_name: str
    permissions: list[str]
    is_active: bool = False


class WorkspaceDetail(WorkspaceSummary):
    counts: WorkspaceCounts


class ActiveWorkspaceOut(BaseModel):
    active_workspace_id: UUID
    kind: WorkspaceKind
    name: str
    role_key: str


class CommandWorkspaceCard(BaseModel):
    workspace_id: UUID
    name: str
    slug: str | None
    kind: WorkspaceKind
    role_key: str
    counts: WorkspaceCounts


class CommandOperationsSummary(BaseModel):
    priorities: list[dict] = Field(default_factory=list)
    active_projects: list[dict] = Field(default_factory=list)
    workforce: dict = Field(default_factory=dict)
    pending_decisions: int = 0
    pending_connector_approvals: int = 0
    alerts: list[dict] = Field(default_factory=list)
    recent_deliverables: list[dict] = Field(default_factory=list)
    upcoming_deadlines: list[dict] = Field(default_factory=list)


class CommandPersonalSummary(BaseModel):
    focus_open: list[dict] = Field(default_factory=list)
    upcoming_deadlines: list[dict] = Field(default_factory=list)


class CommandSummaryOut(BaseModel):
    mode: Literal["command"] = "command"
    isolation: Literal["strict_federated_read_only"] = "strict_federated_read_only"
    organization_name: str
    personal: CommandWorkspaceCard | None
    company: CommandWorkspaceCard | None
    company_operations: CommandOperationsSummary | None = None
    personal_overview: CommandPersonalSummary | None = None


class MemberOut(BaseModel):
    id: UUID
    user_id: UUID
    email: str
    name: str
    role_key: str
    role_name: str
    status: str
    created_at: datetime


class PolicyOut(BaseModel):
    id: UUID
    key: str
    label: str
    description: str
    domain: str
    autonomy_level: int
    requires_human_approval: bool
    locked_approval: bool
    updated_at: datetime


class PolicyPatch(BaseModel):
    autonomy_level: int = Field(ge=0, le=4)
    requires_human_approval: bool
