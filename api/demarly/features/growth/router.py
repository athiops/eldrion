"""REST routes for Eldrion Growth, Market Intelligence & Revenue Pipeline (`/api/growth/*`)."""

from __future__ import annotations

from typing import Annotated, Any
from uuid import UUID

from fastapi import APIRouter, Depends, Query

from demarly.auth import Principal, current_principal

from . import acquisition_pack, orchestration, sales_execution, service
from .schemas import (
    CompanyCreate,
    CompetitorCreate,
    ContactCreate,
    MarketCreate,
    OfferCreate,
    OfferPatch,
    OutreachCreate,
    PipelineCreate,
    PipelinePatch,
    ProposalCreate,
    ProspectEvidenceRefresh,
    QuotationCreate,
    QuotationPricingPatch,
    RetentionCreate,
    RetentionPatch,
    RevenueEntryCreate,
    SalesEventCreate,
)

router = APIRouter(prefix="/growth", tags=["growth"])
Owner = Annotated[Principal, Depends(current_principal)]


@router.post("/bootstrap")
async def bootstrap(principal: Owner) -> list[dict[str, Any]]:
    return await service.bootstrap_growth_workforce(principal.tenant_id, principal.user_id)


@router.get("/cmo-dashboard")
async def cmo_dashboard(principal: Owner) -> dict[str, Any]:
    return await service.cmo_dashboard(principal.tenant_id)


@router.get("/cro-dashboard")
async def cro_dashboard(principal: Owner, include_simulated: bool = Query(False)) -> dict[str, Any]:
    return await service.cro_dashboard(principal.tenant_id, include_simulated=include_simulated)


@router.get("/markets")
async def list_markets(principal: Owner) -> list[dict[str, Any]]:
    return await service.list_markets(principal.tenant_id)


@router.post("/markets", status_code=201)
async def create_market(body: MarketCreate, principal: Owner) -> dict[str, Any]:
    return await service.create_market(principal.tenant_id, principal.user_id, body.model_dump())


@router.get("/competitors")
async def list_competitors(principal: Owner) -> list[dict[str, Any]]:
    return await service.list_competitors(principal.tenant_id)


@router.post("/competitors", status_code=201)
async def create_competitor(body: CompetitorCreate, principal: Owner) -> dict[str, Any]:
    return await service.create_competitor(principal.tenant_id, body.model_dump())


@router.get("/companies")
async def list_companies(principal: Owner) -> list[dict[str, Any]]:
    return await service.list_companies(principal.tenant_id)


@router.post("/companies", status_code=201)
async def create_company(body: CompanyCreate, principal: Owner) -> dict[str, Any]:
    return await service.create_company(principal.tenant_id, principal.user_id, body.model_dump())


@router.get("/contacts")
async def list_contacts(principal: Owner) -> list[dict[str, Any]]:
    return await service.list_contacts(principal.tenant_id)


@router.post("/contacts", status_code=201)
async def create_contact(body: ContactCreate, principal: Owner) -> dict[str, Any]:
    return await service.create_contact(principal.tenant_id, body.model_dump())


@router.get("/offers")
async def list_offers(principal: Owner) -> list[dict[str, Any]]:
    return await service.list_offers(principal.tenant_id)


@router.post("/offers", status_code=201)
async def create_offer(body: OfferCreate, principal: Owner) -> dict[str, Any]:
    return await service.create_offer(principal.tenant_id, principal.user_id, body.model_dump())


@router.post("/offers/seed-phase7")
async def seed_phase7_offers(principal: Owner) -> list[dict[str, Any]]:
    return await service.seed_phase7_offers(principal.tenant_id, principal.user_id)


@router.patch("/offers/{offer_id}")
async def update_offer(offer_id: UUID, body: OfferPatch, principal: Owner) -> dict[str, Any]:
    return await service.update_offer(
        principal.tenant_id, principal.user_id, offer_id, body.model_dump(exclude_unset=True)
    )


@router.post("/offers/{offer_id}/request-pricing-approval")
async def request_offer_pricing_approval(offer_id: UUID, principal: Owner) -> dict[str, Any]:
    return await service.request_offer_pricing_approval(principal.tenant_id, principal.user_id, offer_id)


@router.get("/pipeline")
async def list_pipeline(
    principal: Owner,
    stage: str | None = Query(None),
    include_simulated: bool = Query(False),
) -> list[dict[str, Any]]:
    return await service.list_pipeline(principal.tenant_id, stage=stage, include_simulated=include_simulated)


@router.post("/pipeline", status_code=201)
async def create_pipeline(body: PipelineCreate, principal: Owner) -> dict[str, Any]:
    return await service.create_pipeline_item(principal.tenant_id, principal.user_id, body.model_dump())


@router.patch("/pipeline/{item_id}")
async def update_pipeline(item_id: UUID, body: PipelinePatch, principal: Owner) -> dict[str, Any]:
    return await service.update_pipeline_item(
        principal.tenant_id, principal.user_id, item_id, body.model_dump(exclude_unset=True)
    )


@router.get("/outreach")
async def list_outreach(principal: Owner) -> list[dict[str, Any]]:
    return await service.list_outreach(principal.tenant_id)


@router.post("/outreach", status_code=201)
async def create_outreach(body: OutreachCreate, principal: Owner) -> dict[str, Any]:
    return await service.create_outreach_draft(principal.tenant_id, principal.user_id, body.model_dump())


@router.post("/outreach/{draft_id}/submit-approval")
async def submit_outreach(draft_id: UUID, principal: Owner) -> dict[str, Any]:
    return await service.submit_outreach_for_approval(principal.tenant_id, principal.user_id, draft_id)


@router.post("/outreach/{draft_id}/send")
async def send_outreach(draft_id: UUID, principal: Owner) -> dict[str, Any]:
    return await service.send_outreach(principal.tenant_id, principal.user_id, draft_id)


@router.get("/revenue")
async def list_revenue(principal: Owner) -> list[dict[str, Any]]:
    return await service.list_revenue_entries(principal.tenant_id)


@router.get("/revenue/summary")
async def revenue_summary(principal: Owner, include_simulated: bool = Query(False)) -> dict[str, Any]:
    return await service.revenue_summary(principal.tenant_id, include_simulated=include_simulated)


@router.get("/profitability")
async def profitability(principal: Owner) -> dict[str, Any]:
    return await service.profitability_report(principal.tenant_id)


@router.get("/founder-brief")
async def founder_brief(principal: Owner) -> dict[str, Any]:
    return await service.founder_revenue_brief(principal.tenant_id)


@router.get("/retention")
async def list_retention(principal: Owner, include_simulated: bool = Query(False)) -> list[dict[str, Any]]:
    return await service.list_retention(principal.tenant_id, include_simulated=include_simulated)


@router.post("/retention", status_code=201)
async def create_retention(body: RetentionCreate, principal: Owner) -> dict[str, Any]:
    return await service.create_retention(principal.tenant_id, body.model_dump())


@router.patch("/retention/{retention_id}")
async def update_retention(retention_id: UUID, body: RetentionPatch, principal: Owner) -> dict[str, Any]:
    return await service.update_retention(principal.tenant_id, retention_id, body.model_dump(exclude_unset=True))


@router.post("/revenue", status_code=201)
async def create_revenue(body: RevenueEntryCreate, principal: Owner) -> dict[str, Any]:
    return await service.create_revenue_entry(principal.tenant_id, principal.user_id, body.model_dump())


# --- Phase 7 Checkpoint 2: Prospect Intelligence & Agent Research Orchestration ---


@router.post("/prospects/seed-phase7")
async def seed_phase7_prospects(principal: Owner) -> dict[str, Any]:
    return await service.seed_phase7_prospects(principal.tenant_id, principal.user_id)


@router.get("/prospects")
async def list_prospects(
    principal: Owner,
    geography: str | None = Query(None),
    industry: str | None = Query(None),
    qualification: str | None = Query(None),
    offer_key: str | None = Query(None),
    min_score: int | None = Query(None, ge=0, le=100),
    search: str | None = Query(None),
    sort_by: str = Query("score_desc"),
) -> dict[str, Any]:
    return await service.list_prospect_intelligence(
        principal.tenant_id,
        geography=geography,
        industry=industry,
        qualification=qualification,
        offer_key=offer_key,
        min_score=min_score,
        search=search,
        sort_by=sort_by,
    )


@router.post("/prospects/{company_id}/score")
async def score_prospect_endpoint(company_id: UUID, principal: Owner) -> dict[str, Any]:
    return await service.score_company_prospect(
        principal.tenant_id, principal.user_id, company_id, reason="Manual 10-factor rescore"
    )


@router.patch("/prospects/{company_id}/evidence")
async def refresh_prospect_evidence(
    company_id: UUID, body: ProspectEvidenceRefresh, principal: Owner
) -> dict[str, Any]:
    return await service.refresh_prospect_evidence(
        principal.tenant_id, principal.user_id, company_id, body.model_dump(exclude_unset=True)
    )


@router.post("/prospects/{company_id}/research")
async def run_prospect_research(company_id: UUID, principal: Owner) -> dict[str, Any]:
    return await orchestration.run_prospect_research(principal.tenant_id, principal.user_id, company_id)


@router.get("/prospects/{company_id}/research")
async def get_prospect_research(company_id: UUID, principal: Owner) -> dict[str, Any]:
    return await orchestration.get_company_research_state(principal.tenant_id, company_id)


@router.post("/prospects/research-steps/{step_id}/retry")
async def retry_research_step(step_id: UUID, principal: Owner) -> dict[str, Any]:
    return await orchestration.retry_research_step(principal.tenant_id, principal.user_id, step_id)


# --- Phase 7 Checkpoint 3: Sales Execution & Customer Conversion ---


@router.get("/proposals")
async def list_proposals(principal: Owner, include_simulated: bool = Query(False)) -> list[dict[str, Any]]:
    return await sales_execution.list_proposals(principal.tenant_id, include_simulated=include_simulated)


@router.post("/proposals", status_code=201)
async def create_proposal(body: ProposalCreate, principal: Owner) -> dict[str, Any]:
    return await sales_execution.create_proposal(principal.tenant_id, principal.user_id, body.model_dump())


@router.post("/proposals/{proposal_id}/submit-approval")
async def submit_proposal_approval(proposal_id: UUID, principal: Owner) -> dict[str, Any]:
    return await sales_execution.submit_proposal_for_approval(principal.tenant_id, principal.user_id, proposal_id)


@router.post("/proposals/{proposal_id}/deliver")
async def deliver_proposal(proposal_id: UUID, principal: Owner) -> dict[str, Any]:
    return await sales_execution.deliver_proposal(principal.tenant_id, principal.user_id, proposal_id)


@router.get("/quotations")
async def list_quotations(principal: Owner, include_simulated: bool = Query(False)) -> list[dict[str, Any]]:
    return await sales_execution.list_quotations(principal.tenant_id, include_simulated=include_simulated)


@router.post("/quotations", status_code=201)
async def create_quotation(body: QuotationCreate, principal: Owner) -> dict[str, Any]:
    return await sales_execution.create_quotation(principal.tenant_id, principal.user_id, body.model_dump())


@router.post("/quotations/{quote_id}/submit-approval")
async def submit_quotation_approval(quote_id: UUID, principal: Owner) -> dict[str, Any]:
    return await sales_execution.submit_quotation_for_approval(principal.tenant_id, principal.user_id, quote_id)


@router.patch("/quotations/{quote_id}/pricing")
async def update_quotation_pricing(
    quote_id: UUID, body: QuotationPricingPatch, principal: Owner
) -> dict[str, Any]:
    return await sales_execution.update_quotation_pricing(
        principal.tenant_id, principal.user_id, quote_id, body.model_dump(exclude_unset=True)
    )


@router.get("/sales-events")
async def list_sales_events(principal: Owner, include_simulated: bool = Query(False)) -> list[dict[str, Any]]:
    return await sales_execution.list_sales_events(principal.tenant_id, include_simulated=include_simulated)


@router.post("/sales-events", status_code=201)
async def create_sales_event(body: SalesEventCreate, principal: Owner) -> dict[str, Any]:
    return await sales_execution.record_sales_event(principal.tenant_id, principal.user_id, body.model_dump())


@router.get("/approval-history")
async def list_approval_history(
    principal: Owner,
    entity_type: str | None = Query(None),
    entity_id: UUID | None = Query(None),
) -> list[dict[str, Any]]:
    return await sales_execution.get_approval_history(
        principal.tenant_id, entity_type=entity_type, entity_id=entity_id
    )


@router.get("/conversion-metrics")
async def get_conversion_metrics(
    principal: Owner, include_simulated: bool = Query(False)
) -> dict[str, Any]:
    return await sales_execution.conversion_metrics(principal.tenant_id, include_simulated=include_simulated)


@router.get("/daily-briefing")
async def get_daily_briefing(principal: Owner) -> dict[str, Any]:
    return await sales_execution.founder_daily_briefing_v2(principal.tenant_id)


# --- Phase 7 Checkpoint 6: Top-5 Acquisition Dossiers, Delivery Pack & Revenue Target Plan ---


@router.get("/acquisition-dossiers")
async def get_acquisition_dossiers(principal: Owner) -> dict[str, Any]:
    await sales_execution.exec_service._require_company_tenant(principal.tenant_id)
    return await acquisition_pack.get_acquisition_pack()


@router.post("/acquisition-dossiers/seed")
async def seed_acquisition_dossiers(principal: Owner) -> dict[str, Any]:
    return await acquisition_pack.seed_checkpoint6_pack(principal.tenant_id, principal.user_id)


@router.get("/revenue-execution")
async def get_revenue_execution(principal: Owner) -> dict[str, Any]:
    return await acquisition_pack.revenue_execution_overview(principal.tenant_id)
