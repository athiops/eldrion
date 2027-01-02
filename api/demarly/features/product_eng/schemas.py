"""Pydantic schemas for Eldrion Product Engineering & Innovation."""

from __future__ import annotations

from typing import Literal
from uuid import UUID

from pydantic import BaseModel, Field

LifecycleStage = Literal[
    "idea", "market_validation", "requirements", "architecture", "design",
    "development", "testing", "security_review", "release", "monitoring", "iteration",
]
HealthStatus = Literal["healthy", "degraded", "at_risk", "paused"]
ArtifactKind = Literal[
    "prd", "tech_spec", "adr", "design_spec", "roadmap",
    "test_report", "security_review", "changelog", "build_evidence",
]
ArtifactStatus = Literal["draft", "in_review", "approved", "superseded"]
IssueKind = Literal["bug", "tech_debt", "security_finding", "improvement"]
Severity = Literal["low", "medium", "high", "critical"]
IssueStatus = Literal["open", "in_progress", "resolved", "accepted_risk", "wont_fix"]


class ProductCreate(BaseModel):
    name: str = Field(min_length=2, max_length=200)
    summary: str = Field(default="", max_length=4000)
    target_users: str = Field(default="", max_length=1000)
    problem_statement: str = Field(default="", max_length=2000)
    mvp_scope: str = Field(default="", max_length=2000)
    repo_url: str = Field(default="", max_length=500)
    branch_name: str = Field(default="", max_length=120)
    owner_executive_id: UUID | None = None
    work_project_id: UUID | None = None
    growth_pipeline_item_id: UUID | None = None


class ProductPatch(BaseModel):
    lifecycle_stage: LifecycleStage | None = None
    health_status: HealthStatus | None = None
    summary: str | None = None
    mvp_scope: str | None = None
    repo_url: str | None = None
    branch_name: str | None = None


class ArtifactCreate(BaseModel):
    kind: ArtifactKind
    title: str = Field(min_length=2, max_length=240)
    body_markdown: str = Field(default="", max_length=50000)
    evidence_ref: str = Field(default="", max_length=500)
    status: ArtifactStatus = "draft"


class IssueCreate(BaseModel):
    kind: IssueKind
    severity: Severity = "medium"
    title: str = Field(min_length=2, max_length=240)
    description: str = Field(default="", max_length=4000)
    evidence_ref: str = Field(default="", max_length=500)
    linked_task_id: UUID | None = None


class IssuePatch(BaseModel):
    status: IssueStatus | None = None
    severity: Severity | None = None
    evidence_ref: str | None = None


class ReleaseCreate(BaseModel):
    version: str = Field(min_length=1, max_length=60)
    branch_name: str = Field(default="", max_length=120)
    commit_sha: str = Field(default="", max_length=64)
    changelog_markdown: str = Field(default="", max_length=20000)
    tests_passed: bool = False
    test_evidence_ref: str = Field(default="", max_length=500)
    security_reviewed: bool = False
    security_ref: str = Field(default="", max_length=500)


class ReleasePatch(BaseModel):
    tests_passed: bool | None = None
    test_evidence_ref: str | None = None
    security_reviewed: bool | None = None
    security_ref: str | None = None
    commit_sha: str | None = None


class DeployReleaseIn(BaseModel):
    confirm_manual_deploy: bool = False
    deployment_url: str = Field(default="", max_length=500)
    evidence_ref: str = Field(default="", max_length=500)
