"""REST routes for Unified External Agent Registry & Workforce Integration (`/api/external-agents/*`)."""

from __future__ import annotations

from typing import Annotated, Any
from uuid import UUID

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel, Field

from demarly.auth import Principal, current_principal

from . import catalog, service

router = APIRouter(prefix="/external-agents", tags=["external-agents"])
Owner = Annotated[Principal, Depends(current_principal)]


class PolicyIn(BaseModel):
    provider_key: str
    allowed_departments: list[str] = Field(default_factory=list, max_length=20)
    allowed_revenue_tasks: list[str] = Field(default_factory=list, max_length=20)
    permission_scopes: list[str] = Field(default_factory=list, max_length=20)
    filesystem_restricted: bool = True
    terminal_restricted: bool = True
    external_send_allowed: bool = False


class DispatchIn(BaseModel):
    task_kind: str = Field(min_length=2, max_length=80)
    title: str = Field(min_length=2, max_length=180)
    brief: str = Field(min_length=2, max_length=6000)
    department: str | None = None
    idempotency_key: str | None = None


class IngestIn(BaseModel):
    event_id: str = Field(min_length=2, max_length=160)
    summary: str = Field(min_length=1, max_length=4000)
    handoff_id: UUID | None = None


@router.get("/providers")
async def get_providers(principal: Owner) -> dict[str, Any]:
    return {
        "providers": list(catalog.PROVIDER_MATRIX),
        "supported_departments": list(catalog.SUPPORTED_DEPARTMENTS),
        "allowed_revenue_tasks": sorted(catalog.ALLOWED_REVENUE_TASKS),
    }


@router.get("")
async def list_external_agents(principal: Owner) -> dict[str, Any]:
    return await service.list_external_agents(principal.tenant_id)


@router.post("/{agent_id}/policy")
async def set_policy(agent_id: UUID, body: PolicyIn, principal: Owner) -> dict[str, Any]:
    return await service.upsert_policy(principal.tenant_id, principal.user_id, agent_id, body.model_dump())


@router.post("/{agent_id}/health-check")
async def health_check(agent_id: UUID, principal: Owner) -> dict[str, Any]:
    return await service.run_health_check(principal.tenant_id, principal.user_id, agent_id)


@router.post("/{agent_id}/dispatch")
async def dispatch_task(agent_id: UUID, body: DispatchIn, principal: Owner) -> dict[str, Any]:
    return await service.dispatch_authorised_task(
        principal.tenant_id,
        principal.user_id,
        agent_id,
        task_kind=body.task_kind,
        title=body.title,
        brief=body.brief,
        department=body.department,
        idempotency_key=body.idempotency_key,
    )


@router.post("/{agent_id}/ingest-result")
async def ingest_result(agent_id: UUID, body: IngestIn, principal: Owner) -> dict[str, Any]:
    return await service.ingest_external_result(
        principal.tenant_id,
        agent_id,
        event_id=body.event_id,
        summary=body.summary,
        handoff_id=body.handoff_id,
    )


@router.post("/{agent_id}/revoke")
async def revoke_agent(agent_id: UUID, principal: Owner) -> dict[str, Any]:
    return await service.revoke_external_agent(principal.tenant_id, principal.user_id, agent_id)


@router.get("/events")
async def list_events(principal: Owner, agent_id: UUID | None = Query(None)) -> list[dict[str, Any]]:
    return await service.list_events(principal.tenant_id, agent_id=agent_id)
