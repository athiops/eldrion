"""REST routes for Eldrion Phases 3 & 4: AI Executive Office, Revisions & Model Management,
Departments & OKRs CRUD, Workforce, Bounded DAG Coordination, Live Execution, Deliverables,
Operational Alerts, and Founder Decision Center (with merged Connector Approvals)."""

from __future__ import annotations

from typing import Annotated, Any
from uuid import UUID

from fastapi import APIRouter, Depends, Query

from demarly.auth import Principal, current_principal

from . import operations, service
from .schemas import (
    AgentAssignmentIn,
    AgentAssignmentOut,
    CoordinationRunCreate,
    CoordinationStepCreate,
    CoordinationStepResultIn,
    DecisionAct,
    DecisionCreate,
    DeliverableCreate,
    DeliverablePatch,
    DepartmentOut,
    DepartmentPatch,
    ExecuteRunIn,
    ExecutiveOut,
    ExecutiveRevisionCreate,
    KeyResultCreate,
    KeyResultPatch,
    ObjectiveCreate,
    ObjectivePatch,
    ReportGenerateIn,
    RevisionActivateIn,
)

router = APIRouter(prefix="/executives", tags=["executives"])
Owner = Annotated[Principal, Depends(current_principal)]


@router.get("", response_model=list[ExecutiveOut])
async def list_executives(principal: Owner) -> list[ExecutiveOut]:
    return [ExecutiveOut(**r) for r in await service.list_executives(principal.tenant_id, principal.user_id)]


@router.get("/provider-status")
async def provider_status(principal: Owner) -> dict[str, Any]:
    return await service.get_provider_status(principal.tenant_id)


@router.get("/workforce")
async def list_workforce(principal: Owner) -> list[dict[str, Any]]:
    return await operations.list_workforce(principal.tenant_id)


@router.get("/departments", response_model=list[DepartmentOut])
async def list_departments(principal: Owner) -> list[DepartmentOut]:
    return [DepartmentOut(**r) for r in await service.list_departments(principal.tenant_id, principal.user_id)]


@router.patch("/departments/{department_id}")
async def update_department(department_id: UUID, body: DepartmentPatch, principal: Owner) -> dict[str, Any]:
    return await service.update_department(
        principal.tenant_id, principal.user_id, department_id, body.model_dump(exclude_unset=True)
    )


@router.get("/departments/{department_id}/agents", response_model=list[AgentAssignmentOut])
async def list_dept_agents(department_id: UUID, principal: Owner) -> list[AgentAssignmentOut]:
    return [AgentAssignmentOut(**r) for r in await service.list_department_agents(principal.tenant_id, department_id)]


@router.post("/departments/{department_id}/agents", response_model=AgentAssignmentOut, status_code=201)
async def assign_agent(department_id: UUID, body: AgentAssignmentIn, principal: Owner) -> AgentAssignmentOut:
    row = await service.assign_agent_to_department(
        principal.tenant_id,
        principal.user_id,
        department_id,
        agent_id=body.agent_id,
        role_label=body.role_label,
        allowed_scopes=body.allowed_scopes,
    )
    return AgentAssignmentOut(**row)


@router.get("/objectives")
async def list_objectives(
    principal: Owner,
    department_id: UUID | None = Query(None),
    include_archived: bool = Query(False),
) -> list[dict[str, Any]]:
    return await service.list_objectives(
        principal.tenant_id, department_id=department_id, include_archived=include_archived
    )


@router.post("/objectives", status_code=201)
async def create_objective(body: ObjectiveCreate, principal: Owner) -> dict[str, Any]:
    return await service.create_objective(principal.tenant_id, principal.user_id, body.model_dump())


@router.patch("/objectives/{objective_id}")
async def update_objective(objective_id: UUID, body: ObjectivePatch, principal: Owner) -> dict[str, Any]:
    return await service.update_objective(
        principal.tenant_id,
        objective_id,
        body.model_dump(exclude_unset=True),
        user_id=principal.user_id,
    )


@router.post("/objectives/{objective_id}/archive")
async def archive_objective(objective_id: UUID, principal: Owner) -> dict[str, Any]:
    return await service.archive_objective(principal.tenant_id, principal.user_id, objective_id)


@router.get("/objectives/{objective_id}/history")
async def objective_history(objective_id: UUID, principal: Owner) -> list[dict[str, Any]]:
    return await service.list_okr_history(principal.tenant_id, "objective", objective_id)


@router.post("/objectives/{objective_id}/key-results", status_code=201)
async def create_key_result(objective_id: UUID, body: KeyResultCreate, principal: Owner) -> dict[str, Any]:
    return await service.create_key_result(
        principal.tenant_id, objective_id, body.model_dump(), user_id=principal.user_id
    )


@router.patch("/key-results/{kr_id}")
async def update_key_result(kr_id: UUID, body: KeyResultPatch, principal: Owner) -> dict[str, Any]:
    return await service.update_key_result(
        principal.tenant_id, kr_id, body.model_dump(exclude_unset=True), user_id=principal.user_id
    )


@router.post("/key-results/{kr_id}/archive")
async def archive_key_result(kr_id: UUID, principal: Owner) -> dict[str, Any]:
    return await service.archive_key_result(principal.tenant_id, principal.user_id, kr_id)


@router.get("/key-results/{kr_id}/history")
async def key_result_history(kr_id: UUID, principal: Owner) -> list[dict[str, Any]]:
    return await service.list_okr_history(principal.tenant_id, "key_result", kr_id)


@router.get("/coordination")
async def list_coordination(principal: Owner) -> list[dict[str, Any]]:
    return await service.list_coordination_runs(principal.tenant_id)


@router.post("/coordination", status_code=201)
async def start_coordination(body: CoordinationRunCreate, principal: Owner) -> dict[str, Any]:
    return await service.create_coordination_run(principal.tenant_id, principal.user_id, body.model_dump())


@router.post("/coordination/{run_id}/steps", status_code=201)
async def add_step(run_id: UUID, body: CoordinationStepCreate, principal: Owner) -> dict[str, Any]:
    return await service.add_coordination_step(principal.tenant_id, principal.user_id, run_id, body.model_dump())


@router.post("/coordination/{run_id}/execute")
async def execute_run(run_id: UUID, body: ExecuteRunIn, principal: Owner) -> dict[str, Any]:
    if body.background:
        return await operations.enqueue_coordination_run(
            principal.tenant_id, principal.user_id, run_id, body.model_dump()
        )
    return await operations.execute_coordination_run(
        principal.tenant_id,
        principal.user_id,
        run_id,
        roles=list(body.roles),
        query=body.query,
        create_deliverable_flag=body.create_deliverable,
        deliverable_kind=body.deliverable_kind,
        propose_decision=body.propose_decision,
    )


@router.post("/coordination/{run_id}/cancel")
async def cancel_run(run_id: UUID, principal: Owner) -> dict[str, Any]:
    return await operations.cancel_coordination_run(principal.tenant_id, principal.user_id, run_id)


@router.post("/coordination/steps/{step_id}/result")
async def record_result(step_id: UUID, body: CoordinationStepResultIn, principal: Owner) -> dict[str, Any]:
    return await service.record_step_result(principal.tenant_id, principal.user_id, step_id, body.model_dump())


@router.get("/decision-center")
async def decision_center(principal: Owner) -> dict[str, Any]:
    return await service.list_decision_center(principal.tenant_id)


@router.post("/decisions", status_code=201)
async def create_decision(body: DecisionCreate, principal: Owner) -> dict[str, Any]:
    return await service.create_decision(principal.tenant_id, principal.user_id, body.model_dump())


@router.post("/decisions/{decision_id}/decide")
async def decide(decision_id: UUID, body: DecisionAct, principal: Owner) -> dict[str, Any]:
    return await service.decide_decision(
        principal.tenant_id,
        principal.user_id,
        decision_id,
        decision=body.decision,
        founder_rationale=body.founder_rationale,
        actual_outcome=body.actual_outcome,
    )


@router.get("/reports")
async def list_reports(principal: Owner) -> list[dict[str, Any]]:
    return await service.list_reports(principal.tenant_id)


@router.post("/reports", status_code=201)
async def generate_report(body: ReportGenerateIn, principal: Owner) -> dict[str, Any]:
    return await service.generate_report(
        principal.tenant_id,
        principal.user_id,
        executive_id=body.executive_id,
        period=body.period,
        kind=body.kind,
        query=body.query,
    )


@router.get("/deliverables")
async def list_deliverables(principal: Owner, kind: str | None = Query(None)) -> list[dict[str, Any]]:
    return await operations.list_deliverables(principal.tenant_id, kind=kind)


@router.post("/deliverables", status_code=201)
async def create_deliverable(body: DeliverableCreate, principal: Owner) -> dict[str, Any]:
    return await operations.create_deliverable(principal.tenant_id, principal.user_id, body.model_dump())


@router.patch("/deliverables/{deliverable_id}")
async def update_deliverable(deliverable_id: UUID, body: DeliverablePatch, principal: Owner) -> dict[str, Any]:
    return await operations.update_deliverable(
        principal.tenant_id,
        principal.user_id,
        deliverable_id,
        body.model_dump(exclude_unset=True),
    )


@router.get("/alerts")
async def list_alerts(principal: Owner, include_resolved: bool = Query(False)) -> list[dict[str, Any]]:
    return await operations.list_operational_alerts(principal.tenant_id, include_resolved=include_resolved)


@router.post("/alerts/sweep")
async def sweep_alerts(principal: Owner) -> dict[str, Any]:
    return await operations.sweep_operational_alerts(principal.tenant_id)


@router.post("/alerts/{alert_id}/resolve")
async def resolve_alert(alert_id: UUID, principal: Owner) -> dict[str, Any]:
    return await operations.resolve_operational_alert(principal.tenant_id, alert_id)


# Dynamic executive ID routes placed last so static paths never collide.
@router.get("/{executive_id}/revisions")
async def list_revisions(executive_id: UUID, principal: Owner) -> list[dict[str, Any]]:
    return await service.list_revisions(principal.tenant_id, executive_id)


@router.post("/{executive_id}/revisions")
async def create_revision(executive_id: UUID, body: ExecutiveRevisionCreate, principal: Owner) -> dict[str, Any]:
    return await service.create_revision(
        principal.tenant_id,
        principal.user_id,
        executive_id,
        mandate=body.mandate,
        bound_agent_id=body.bound_agent_id,
        provider_kind=body.provider_kind,
        model_name=body.model_name,
        model_profile_ref=body.model_profile_ref,
        can_delegate_to=body.can_delegate_to,
        change_note=body.change_note,
    )


@router.post("/{executive_id}/revisions/{revision_id}/activate")
async def activate_revision(
    executive_id: UUID,
    revision_id: UUID,
    body: RevisionActivateIn,
    principal: Owner,
) -> dict[str, Any]:
    return await service.activate_revision(
        principal.tenant_id,
        principal.user_id,
        executive_id,
        revision_id,
        change_note=body.change_note,
    )
