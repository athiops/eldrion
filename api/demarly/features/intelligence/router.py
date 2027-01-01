"""REST routes for Eldrion Phase 2 Scoped Intelligence Core (`/api/intelligence/*`)."""

from __future__ import annotations

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Query

from demarly.auth import Principal, current_principal

from . import service
from .schemas import (
    ContextBundle,
    ContextRequest,
    IntelHit,
    MemoryCreate,
    MemoryOut,
    MemoryPatch,
    ProvenancePatch,
    SearchResponse,
    ShareCreate,
    ShareOut,
)

router = APIRouter(prefix="/intelligence", tags=["intelligence"])
Owner = Annotated[Principal, Depends(current_principal)]


@router.get("/memories", response_model=list[MemoryOut])
async def list_memories(principal: Owner, limit: int = Query(100, ge=1, le=200)) -> list[MemoryOut]:
    return [MemoryOut(**r) for r in await service.list_memories(principal.tenant_id, limit=limit)]


@router.post("/memories", response_model=MemoryOut, status_code=201)
async def create_memory(body: MemoryCreate, principal: Owner) -> MemoryOut:
    return MemoryOut(**(await service.create_memory(principal.tenant_id, principal.user_id, body.model_dump())))


@router.get("/memories/{memory_id}", response_model=MemoryOut)
async def get_memory(memory_id: UUID, principal: Owner) -> MemoryOut:
    return MemoryOut(**(await service.get_memory(principal.tenant_id, memory_id)))


@router.patch("/memories/{memory_id}", response_model=MemoryOut)
async def update_memory(memory_id: UUID, body: MemoryPatch, principal: Owner) -> MemoryOut:
    patch = body.model_dump(exclude_unset=True)
    return MemoryOut(**(await service.update_memory(principal.tenant_id, principal.user_id, memory_id, patch)))


@router.delete("/memories/{memory_id}", status_code=204)
async def delete_memory(memory_id: UUID, principal: Owner) -> None:
    await service.delete_memory(principal.tenant_id, principal.user_id, memory_id)


@router.patch("/pages/{page_id}/provenance")
async def update_page_provenance(page_id: UUID, body: ProvenancePatch, principal: Owner) -> dict:
    return await service.set_page_provenance(
        principal.tenant_id,
        principal.user_id,
        page_id,
        provenance=body.provenance,
        confidence=body.confidence,
        source_ref=body.source_ref,
    )


@router.get("/search", response_model=SearchResponse)
async def search(
    principal: Owner,
    q: str = Query(..., min_length=1, max_length=500),
    limit: int = Query(8, ge=1, le=20),
    include_shared: bool = Query(False),
) -> SearchResponse:
    hits = await service.scoped_search(principal.tenant_id, q, limit=limit, include_shared=include_shared)
    return SearchResponse(query=q, include_shared=include_shared, hits=[IntelHit(**h) for h in hits])


@router.get("/shares", response_model=list[ShareOut])
async def list_shares(principal: Owner) -> list[ShareOut]:
    return [ShareOut(**r) for r in await service.list_shares(principal.tenant_id)]


@router.post("/shares", response_model=ShareOut, status_code=201)
async def create_share(body: ShareCreate, principal: Owner) -> ShareOut:
    row = await service.create_share(
        principal.tenant_id,
        principal.user_id,
        target_tenant_id=body.target_tenant_id,
        resource_type=body.resource_type,
        resource_id=body.resource_id,
        reason=body.reason,
        expires_at=body.expires_at,
    )
    return ShareOut(**row)


@router.delete("/shares/{share_id}", status_code=204)
async def revoke_share(share_id: UUID, principal: Owner) -> None:
    await service.revoke_share(principal.tenant_id, principal.user_id, share_id)


@router.post("/context", response_model=ContextBundle)
async def context(body: ContextRequest, principal: Owner) -> ContextBundle:
    bundle = await service.assemble_context(
        principal.tenant_id,
        body.query,
        limit=body.limit,
        max_chars=body.max_chars,
        include_shared=body.include_shared,
    )
    return ContextBundle(**bundle)
