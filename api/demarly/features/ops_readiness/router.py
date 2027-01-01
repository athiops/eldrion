"""REST route for Live Operations Readiness (`/api/ops-readiness`)."""

from __future__ import annotations

from typing import Annotated, Any

from fastapi import APIRouter, Depends, Response

from demarly.auth import Principal, current_principal

from . import service

router = APIRouter(prefix="/ops-readiness", tags=["ops-readiness"])
Owner = Annotated[Principal, Depends(current_principal)]


@router.get("")
async def get_ops_readiness(principal: Owner, response: Response) -> dict[str, Any]:
    response.headers["Cache-Control"] = "no-store"
    return await service.build_ops_readiness(principal.tenant_id)
