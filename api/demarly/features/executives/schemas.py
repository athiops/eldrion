"""Pydantic schemas for Eldrion Phases 3 & 4: Executive Office, Revisions, Departments, OKRs,
Workforce, Bounded DAG Coordination, Live Execution, Deliverables, Alerts & Decision Center."""

from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal
from typing import Any, Literal
from uuid import UUID

from pydantic import BaseModel, Field

RoleKey = Literal["ceo", "coo", "cto", "cfo", "cmo", "cpo", "cro", "cso", "chro"]
ProviderKind = Literal["workspace_default", "openai_compatible", "openrouter", "anthropic_compatible"]
DecisionCategory = Literal[
    "strategy", "operational", "engineering", "finance", "legal", "hiring",
    "external_comms", "publishing", "destructive", "security_policy",
    "product_launch", "marketing", "risk",
]
DecisionStatus = Literal["pending", "approved", "rejected", "revision_requested", "deferred"]
ObjectiveStatus = Literal["draft", "active", "at_risk", "blocked", "achieved", "missed"]
KeyResultStatus = Literal["active", "achieved", "at_risk", "missed"]
StepStatus = Literal[
    "queued", "delegated", "working", "review_required",
    "verified", "conflict", "failed", "timed_out", "cancelled", "escalated",
]
Confidence = Literal["high", "medium", "low"]
DeliverableKind = Literal[
    "research_report", "strategy_doc", "tech_spec", "product_requirements",
    "marketing_plan", "financial_analysis", "project_plan", "executive_report",
]
DeliverableStatus = Literal["draft", "in_review", "approved", "archived"]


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
    provider_kind: str = "workspace_default"
    model_name: str | None = None
    model_profile_ref: str | None
    autonomy_level: int = 1
    change_note: str = ""
    restored_from_revision_id: UUID | None = None
    created_by: UUID | None = None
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
    provider_kind: ProviderKind | None = None
    model_name: str | None = Field(default=None, max_length=200)
    model_profile_ref: str | None = Field(default=None, max_length=200)
    autonomy_level: int | None = Field(default=None, ge=0, le=4)
    can_delegate_to: list[RoleKey] | None = None
    change_note: str = Field(default="", max_length=500)


class RevisionActivateIn(BaseModel):
    change_note: str = Field(default="Activated historical revision", max_length=500)


class DepartmentPatch(BaseModel):
    name: str | None = Field(default=None, min_length=2, max_length=120)
    description: str | None = Field(default=None, max_length=1000)
    owner_executive_id: UUID | None = None
    status: Literal["active", "paused"] | None = None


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
    owner_executive_id: UUID | None = None
    linked_project_id: UUID | None = None
    linked_milestone_id: UUID | None = None
    due_date: date | None = None
    risks: str = ""
    blockers: str = ""
    dependencies_note: str = ""


class ObjectivePatch(BaseModel):
    title: str | None = Field(default=None, min_length=2, max_length=240)
    description: str | None = Field(default=None, max_length=4000)
    review_period: str | None = Field(default=None, max_length=32)
    owner_executive_id: UUID | None = None
    linked_project_id: UUID | None = None
    linked_milestone_id: UUID | None = None
    due_date: date | None = None
    status: ObjectiveStatus | None = None
    risks: str | None = None
    blockers: str | None = None
    dependencies_note: str | None = None
    evidence_summary: str | None = None
    note: str = Field(default="", max_length=500)


class KeyResultCreate(BaseModel):
    title: str = Field(min_length=2, max_length=240)
    metric_unit: str = Field(default="count", max_length=40)
    baseline_value: Decimal = Decimal("0")
    current_value: Decimal = Decimal("0")
    target_value: Decimal = Decimal("1")
    linked_task_id: UUID | None = None
    due_date: date | None = None
    notes: str = Field(default="", max_length=2000)
    evidence_ref: str = ""


class KeyResultPatch(BaseModel):
    title: str | None = Field(default=None, min_length=2, max_length=240)
    metric_unit: str | None = Field(default=None, max_length=40)
    target_value: Decimal | None = None
    current_value: Decimal | None = None
    linked_task_id: UUID | None = None
    due_date: date | None = None
    notes: str | None = None
    status: KeyResultStatus | None = None
    evidence_ref: str | None = None
    note: str = Field(default="", max_length=500)


class CoordinationRunCreate(BaseModel):
    objective: str = Field(min_length=3, max_length=2000)
    initiator_role: RoleKey = "ceo"
    max_depth: int = Field(default=3, ge=1, le=5)
    max_steps: int = Field(default=12, ge=1, le=30)
    max_retries: int = Field(default=2, ge=0, le=5)
    delegation_timeout_seconds: int = Field(default=600, ge=30, le=86400)
    execution_budget_tokens: int = Field(default=50000, ge=1000, le=1000000)
    idempotency_key: str | None = Field(default=None, max_length=120)


class CoordinationStepCreate(BaseModel):
    parent_step_id: UUID | None = None
    from_executive_id: UUID
    to_executive_id: UUID | None = None
    to_agent_id: UUID | None = None
    instruction: str = Field(min_length=3, max_length=4000)
    dispatch_handoff: bool = False
    delegated_scopes: list[str] = Field(default_factory=list, max_length=20)
    idempotency_key: str | None = Field(default=None, max_length=120)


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


class ExecuteRunIn(BaseModel):
    roles: list[RoleKey] = Field(default_factory=lambda: ["cto", "cpo", "cmo", "cfo", "coo"], max_length=8)
    query: str = Field(default="", max_length=300)
    background: bool = False
    create_deliverable: bool = True
    deliverable_kind: DeliverableKind = "strategy_doc"
    propose_decision: bool = True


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
    kind: Literal["department_brief", "ceo_consolidation", "escalation", "daily_brief", "weekly_brief"] = (
        "department_brief"
    )
    query: str = Field(default="company priorities", max_length=300)


class CeoReportIn(BaseModel):
    kind: Literal["daily_brief", "weekly_brief", "ceo_consolidation"] = "daily_brief"
    period: str | None = Field(default=None, max_length=32)
    query: str = Field(default="company priorities risks blockers", max_length=300)


class StepDispatchIn(BaseModel):
    agent_id: UUID
    delegated_scopes: list[str] = Field(default_factory=list, max_length=20)
    idempotency_key: str | None = Field(default=None, max_length=120)


class AutonomyEvaluateIn(BaseModel):
    executive_id: UUID | None = None
    domain: str = Field(default="general", max_length=40)
    action_kind: str = Field(default="execute", max_length=80)
    required_level: int = Field(default=1, ge=0, le=4)


class DeliverableCreate(BaseModel):
    kind: DeliverableKind
    title: str = Field(min_length=2, max_length=240)
    summary: str = Field(default="", max_length=1000)
    body_markdown: str = Field(default="", max_length=50000)
    provenance_citations: list[dict[str, Any]] = Field(default_factory=list)
    author_executive_id: UUID | None = None
    department_id: UUID | None = None
    run_id: UUID | None = None
    linked_project_id: UUID | None = None


class DeliverablePatch(BaseModel):
    title: str | None = Field(default=None, min_length=2, max_length=240)
    summary: str | None = Field(default=None, max_length=1000)
    body_markdown: str | None = Field(default=None, max_length=50000)
    status: DeliverableStatus | None = None
