"""REST routes for Eldrion Unified Personal & Company Email Intelligence (`/api/email/*`)."""

from __future__ import annotations

from typing import Annotated, Any
from uuid import UUID

from fastapi import APIRouter, Depends, Query

from demarly.auth import Principal, current_principal

from . import classifier, service
from .schemas import (
    AccountConnectIn,
    DraftCreateIn,
    DraftPatchIn,
    FollowupCreateIn,
    FollowupPatchIn,
    MessageIngestIn,
    OAuthCallbackIn,
)

router = APIRouter(prefix="/email", tags=["email"])
Owner = Annotated[Principal, Depends(current_principal)]


@router.get("/oauth-status")
async def oauth_status(principal: Owner) -> dict[str, Any]:
    return {"providers": service.oauth_status(), "specialists": list(classifier.EMAIL_SPECIALISTS)}


@router.get("/oauth/{provider}/authorize")
async def oauth_authorize(
    provider: str,
    principal: Owner,
    redirect_uri: str = Query(..., min_length=8, max_length=500),
    address_hint: str = Query("", max_length=240),
) -> dict[str, Any]:
    return await service.start_oauth(
        principal.tenant_id,
        principal.user_id,
        provider=provider,
        redirect_uri=redirect_uri,
        address_hint=address_hint,
    )


@router.post("/oauth/{provider}/callback", status_code=201)
async def oauth_callback(
    provider: str,
    body: OAuthCallbackIn,
    principal: Owner,
) -> dict[str, Any]:
    return await service.complete_oauth(
        principal.tenant_id,
        principal.user_id,
        provider=provider,
        code=body.code,
        state=body.state,
        address=body.address,
    )


@router.post("/accounts/{account_id}/sync")
async def sync_account(account_id: UUID, principal: Owner) -> dict[str, Any]:
    return await service.sync_account(principal.tenant_id, principal.user_id, account_id)


@router.get("/accounts")
async def list_accounts(principal: Owner) -> list[dict[str, Any]]:
    return await service.list_accounts(principal.tenant_id)


@router.post("/accounts", status_code=201)
async def connect_account(body: AccountConnectIn, principal: Owner) -> dict[str, Any]:
    return await service.connect_account(principal.tenant_id, principal.user_id, body.model_dump())


@router.delete("/accounts/{account_id}", status_code=204)
async def disconnect_account(account_id: UUID, principal: Owner) -> None:
    await service.disconnect_account(principal.tenant_id, principal.user_id, account_id)


@router.post("/messages/ingest", status_code=201)
async def ingest_message(body: MessageIngestIn, principal: Owner) -> dict[str, Any]:
    return await service.ingest_message(principal.tenant_id, body.model_dump())


@router.get("/threads")
async def list_threads(principal: Owner, priority: str | None = Query(None)) -> list[dict[str, Any]]:
    return await service.list_threads(principal.tenant_id, priority=priority)


@router.get("/threads/{thread_id}")
async def get_thread(thread_id: UUID, principal: Owner) -> dict[str, Any]:
    return await service.get_thread(principal.tenant_id, thread_id)


@router.post("/threads/{thread_id}/escalate-enquiry", status_code=201)
async def escalate_enquiry(thread_id: UUID, principal: Owner) -> dict[str, Any]:
    return await service.escalate_enquiry_to_growth(principal.tenant_id, principal.user_id, thread_id)


@router.get("/drafts")
async def list_drafts(principal: Owner) -> list[dict[str, Any]]:
    return await service.list_drafts(principal.tenant_id)


@router.post("/drafts", status_code=201)
async def create_draft(body: DraftCreateIn, principal: Owner) -> dict[str, Any]:
    return await service.create_draft(principal.tenant_id, principal.user_id, body.model_dump())


@router.patch("/drafts/{draft_id}")
async def update_draft(draft_id: UUID, body: DraftPatchIn, principal: Owner) -> dict[str, Any]:
    return await service.update_draft(principal.tenant_id, draft_id, body.model_dump(exclude_unset=True))


@router.post("/drafts/{draft_id}/submit-approval")
async def submit_draft(draft_id: UUID, principal: Owner) -> dict[str, Any]:
    return await service.submit_draft_for_approval(principal.tenant_id, principal.user_id, draft_id)


@router.post("/drafts/{draft_id}/send")
async def send_draft(draft_id: UUID, principal: Owner) -> dict[str, Any]:
    return await service.send_draft(principal.tenant_id, principal.user_id, draft_id)


@router.get("/followups")
async def list_followups(principal: Owner) -> list[dict[str, Any]]:
    return await service.list_followups(principal.tenant_id)


@router.post("/followups", status_code=201)
async def create_followup(body: FollowupCreateIn, principal: Owner) -> dict[str, Any]:
    return await service.create_followup(principal.tenant_id, body.model_dump())


@router.patch("/followups/{followup_id}")
async def update_followup(followup_id: UUID, body: FollowupPatchIn, principal: Owner) -> dict[str, Any]:
    return await service.update_followup(principal.tenant_id, followup_id, body.status)
