"""Pydantic schemas for Eldrion Phase 3: Executive Office, Departments, OKRs, Coordination, Decisions."""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from typing import Any, Literal
from uuid import UUID

from pydantic import BaseModel, Field

RoleKey = Literal["ceo", "coo", "cto", "cfo", "cmo", "cpo", "cro", "cso", "chro"]
DecisionCategory = Literal[
    "strategy", "operational", "engineering", "finance", "legal", "hiring",
    "external_comms", "publishing", "destructive", "product_launch", "marketing", "risk",
]
DecisionStatus = Literal["pending", "approved", "rejected", "revision_requested", "deferred"]
ObjectiveStatus = Literal["draft", "active", "at_risk", "blocked", "achieved", "missed"]
KeyResultStatus = Literal["active", "achieved", "at_risk", "missed"]
StepStatus = Literal[
    "queued", "delegated", "working", "review_required",
    "verified", "conflict", "failed", "timed_out", "cancelled", "escalated",
]
Confidence = Literal["high", "medium", "low"]


class ExecutiveRevisionOut(BaseModel):
    id: UUID
    version: int
    mandate: str
    responsibilities: list[str]
    domain_boundaries: list[str]
    context_requirements: list[str]
    reporting_obligations: list[str]
    escalation_conditions: list[str]
    conflict_policy: str
    policy_domain: str
    can_delegate_to: list[str]
    bound_agent_id: UUID | None
    model_profile_ref: str | None
    created_at: datetime


class ExecutiveOut(BaseModel):
    id: UUID
    role_key: RoleKey
    title: str
    display_name: str
    reports_to_executive_id: UUID | None
    status: str
    active_revision: ExecutiveRevisionOut | None
    department_id: UUID | None = None
    department_name: str | None = None


class ExecutiveRevisionCreate(BaseModel):
    mandate: str | None = Field(default=None, min_length=5, max_length=4000)
    bound_agent_id: UUID | None = None
    model_profile_ref: str | None = Field(default=None, max_length=200)
    can_delegate_to: list[RoleKey] | None = None


class AgentAssignmentIn(BaseModel):
    agent_id: UUID
    role_label: str = Field(default="Specialist", max_length=120)
    allowed_scopes: list[str] = Field(default_factory=list, max_length=20)


class AgentAssignmentOut(BaseModel):
    department_id: UUID
    agent_id: UUID
    agent_name: str
    agent_status: str
    role_label: str
    allowed_scopes: list[str]
    status: str


class DepartmentOut(BaseModel):
    id: UUID
    slug: str
    name: str
    description: str
    owner_executive_id: UUID | None
    owner_role_key: str | None
    owner_display_name: str | None
    status: str
    assigned_agents: int = 0
    active_objectives: int = 0
    pending_decisions: int = 0


class ObjectiveCreate(BaseModel):
    department_id: UUID
    title: str = Field(min_length=2, max_length=240)
    description: str = Field(default="", max_length=4000)
    review_period: str = Field(default="2027-Q1", max_length=32)
    linked_project_id: UUID | None = None
    risks: str = ""
    blockers: str = ""
    dependencies_note: str = ""


class ObjectivePatch(BaseModel):
    status: ObjectiveStatus | None = None
    risks: str | None = None
    blockers: str | None = None
    dependencies_note: str | None = None
    evidence_summary: str | None = None


class KeyResultCreate(BaseModel):
    title: str = Field(min_length=2, max_length=240)
    metric_unit: str = Field(default="count", max_length=40)
    baseline_value: Decimal = Decimal("0")
    current_value: Decimal = Decimal("0")
    target_value: Decimal = Decimal("1")
    linked_task_id: UUID | None = None
    evidence_ref: str = ""


class KeyResultPatch(BaseModel):
    current_value: Decimal | None = None
    status: KeyResultStatus | None = None
    evidence_ref: str | None = None


class CoordinationRunCreate(BaseModel):
    objective: str = Field(min_length=3, max_length=2000)
    initiator_role: RoleKey = "ceo"
    max_depth: int = Field(default=3, ge=1, le=5)
    max_steps: int = Field(default=12, ge=1, le=30)
    max_retries: int = Field(default=2, ge=0, le=5)
    delegation_timeout_seconds: int = Field(default=600, ge=30, le=86400)


class CoordinationStepCreate(BaseModel):
    parent_step_id: UUID | None = None
    from_executive_id: UUID
    to_executive_id: UUID | None = None
    to_agent_id: UUID | None = None
    instruction: str = Field(min_length=3, max_length=4000)
    dispatch_handoff: bool = False


class CoordinationStepResultIn(BaseModel):
    status: StepStatus
    position: str = Field(default="", max_length=2000)
    rationale: str = Field(default="", max_length=4000)
    evidence_refs: list[str] = Field(default_factory=list, max_length=30)
    assumptions: list[str] = Field(default_factory=list, max_length=30)
    risks: list[str] = Field(default_factory=list, max_length=30)
    blocking_objections: list[str] = Field(default_factory=list, max_length=20)
    estimated_cost_usd: Decimal | None = None
    confidence: Confidence | None = None
    result_summary: str = Field(default="", max_length=4000)
    error: str = Field(default="", max_length=2000)


class DecisionCreate(BaseModel):
    requesting_executive_id: UUID
    department_id: UUID | None = None
    run_id: UUID | None = None
    category: DecisionCategory
    title: str = Field(min_length=3, max_length=240)
    summary: str = Field(default="", max_length=4000)
    justification: str = Field(default="", max_length=4000)
    evidence_refs: list[str] = Field(default_factory=list, max_length=30)
    assumptions: list[str] = Field(default_factory=list, max_length=30)
    expected_benefits: str = Field(default="", max_length=2000)
    risks: str = Field(default="", max_length=2000)
    estimated_cost_usd: Decimal | None = None
    conflicting_positions: list[dict[str, Any]] = Field(default_factory=list)
    required_action: str = Field(default="", max_length=1000)
    requires_founder_approval: bool = True


class DecisionAct(BaseModel):
    decision: Literal["approved", "rejected", "revision_requested", "deferred"]
    founder_rationale: str = Field(default="", max_length=2000)
    actual_outcome: str = Field(default="", max_length=2000)


class ReportGenerateIn(BaseModel):
    executive_id: UUID
    period: str = Field(default="2027-Q1", max_length=32)
    kind: Literal["department_brief", "ceo_consolidation", "escalation"] = "department_brief"
    query: str = Field(default="company priorities", max_length=300)
