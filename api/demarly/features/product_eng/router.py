"""REST routes for Eldrion Product Engineering & Innovation (`/api/engineering/*`)."""

from __future__ import annotations

from typing import Annotated, Any
from uuid import UUID

from fastapi import APIRouter, Depends, Query

from demarly.auth import Principal, current_principal

from . import providers, service
from .schemas import (
    ArtifactCreate,
    DeployReleaseIn,
    IssueCreate,
    IssuePatch,
    ProductCreate,
    ProductPatch,
    ReleaseCreate,
    ReleasePatch,
)

router = APIRouter(prefix="/engineering", tags=["engineering"])
Owner = Annotated[Principal, Depends(current_principal)]


@router.get("/integrations")
async def integrations(principal: Owner) -> dict[str, Any]:
    return service.integration_status()


@router.get("/integrations/github/repo")
async def github_repo_status(
    principal: Owner,
    owner: str = Query(..., min_length=1, max_length=100),
    repo: str = Query(..., min_length=1, max_length=100),
) -> dict[str, Any]:
    await service.exec_service._require_company_tenant(principal.tenant_id)
    return await providers.github_repo_overview(principal.tenant_id, owner, repo)


@router.get("/integrations/vercel/deployments")
async def vercel_deployments_status(
    principal: Owner,
    project_id: str = Query(..., min_length=1, max_length=120),
) -> dict[str, Any]:
    await service.exec_service._require_company_tenant(principal.tenant_id)
    return await providers.vercel_project_deployments(principal.tenant_id, project_id)


@router.post("/bootstrap")
async def bootstrap(principal: Owner) -> dict[str, Any]:
    return await service.bootstrap_engineering_workforce(principal.tenant_id, principal.user_id)


@router.get("/products")
async def list_products(principal: Owner) -> list[dict[str, Any]]:
    return await service.list_products(principal.tenant_id)


@router.post("/products", status_code=201)
async def create_product(body: ProductCreate, principal: Owner) -> dict[str, Any]:
    return await service.create_product(principal.tenant_id, principal.user_id, body.model_dump())


@router.post("/products/from-opportunity/{pipeline_item_id}", status_code=201)
async def from_opportunity(pipeline_item_id: UUID, principal: Owner) -> dict[str, Any]:
    return await service.promote_opportunity_to_product(principal.tenant_id, principal.user_id, pipeline_item_id)


@router.patch("/products/{product_id}")
async def update_product(product_id: UUID, body: ProductPatch, principal: Owner) -> dict[str, Any]:
    return await service.update_product(
        principal.tenant_id, principal.user_id, product_id, body.model_dump(exclude_unset=True)
    )


@router.get("/products/{product_id}/artifacts")
async def list_artifacts(product_id: UUID, principal: Owner) -> list[dict[str, Any]]:
    return await service.list_artifacts(principal.tenant_id, product_id)


@router.post("/products/{product_id}/artifacts", status_code=201)
async def create_artifact(product_id: UUID, body: ArtifactCreate, principal: Owner) -> dict[str, Any]:
    return await service.create_artifact(principal.tenant_id, principal.user_id, product_id, body.model_dump())


@router.get("/products/{product_id}/issues")
async def list_issues(product_id: UUID, principal: Owner) -> list[dict[str, Any]]:
    return await service.list_issues(principal.tenant_id, product_id)


@router.post("/products/{product_id}/issues", status_code=201)
async def create_issue(product_id: UUID, body: IssueCreate, principal: Owner) -> dict[str, Any]:
    return await service.create_issue(principal.tenant_id, product_id, body.model_dump())


@router.patch("/issues/{issue_id}")
async def update_issue(issue_id: UUID, body: IssuePatch, principal: Owner) -> dict[str, Any]:
    return await service.update_issue(principal.tenant_id, issue_id, body.model_dump(exclude_unset=True))


@router.get("/products/{product_id}/releases")
async def list_releases(product_id: UUID, principal: Owner) -> list[dict[str, Any]]:
    return await service.list_releases(principal.tenant_id, product_id)


@router.post("/products/{product_id}/releases", status_code=201)
async def create_release(product_id: UUID, body: ReleaseCreate, principal: Owner) -> dict[str, Any]:
    return await service.create_release(principal.tenant_id, product_id, body.model_dump())


@router.patch("/releases/{release_id}")
async def update_release(release_id: UUID, body: ReleasePatch, principal: Owner) -> dict[str, Any]:
    return await service.update_release(principal.tenant_id, release_id, body.model_dump(exclude_unset=True))


@router.post("/releases/{release_id}/submit-approval")
async def submit_release(release_id: UUID, principal: Owner) -> dict[str, Any]:
    return await service.submit_release_for_approval(principal.tenant_id, principal.user_id, release_id)


@router.post("/releases/{release_id}/deploy")
async def deploy_release(
    release_id: UUID,
    principal: Owner,
    body: DeployReleaseIn | None = None,
) -> dict[str, Any]:
    opts = body or DeployReleaseIn()
    return await service.deploy_release(
        principal.tenant_id,
        principal.user_id,
        release_id,
        confirm_manual_deploy=opts.confirm_manual_deploy,
        deployment_url=opts.deployment_url,
        evidence_ref=opts.evidence_ref,
    )
