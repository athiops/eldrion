"""Pydantic schemas for Eldrion Growth, Market Intelligence & Revenue Pipeline."""

from __future__ import annotations

from datetime import date
from decimal import Decimal
from typing import Any, Literal
from uuid import UUID

from pydantic import BaseModel, Field, model_validator

Geography = Literal["india", "international", "global"]
Provenance = Literal["verified", "user_provided", "ai_estimate"]
Confidence = Literal["high", "medium", "low"]
VerificationStatus = Literal["unverified", "verified", "stale", "invalid"]
BillingModel = Literal["one_time", "monthly", "annual", "retainer", "milestone"]
ServiceCategory = Literal["ai_workflow", "custom_software", "automation_integration", "advisory", "other"]
CurrencyCode = Literal["USD", "INR"]
PricingStatus = Literal["estimate", "benchmark_backed", "validated_market"]
PipelineStage = Literal[
    "market", "industry", "target_company", "contact",
    "qualified_lead", "opportunity", "proposal", "negotiation", "won", "lost",
]
OutreachChannel = Literal["email", "linkedin", "call_script", "proposal"]
RevenueKind = Literal[
    "booked", "invoiced", "collected", "renewal",
    "refund", "operating_cost", "delivery_cost", "forecast", "proposed",
]
RevenueStatus = Literal["open", "partial", "paid", "overdue", "renewed", "churned"]


class PaymentMilestone(BaseModel):
    label: str = Field(min_length=2, max_length=160)
    pct: Decimal = Field(gt=0, le=100)
    trigger: str = Field(default="", max_length=240)


class MarketCreate(BaseModel):
    name: str = Field(min_length=2, max_length=200)
    industry: str = Field(min_length=2, max_length=120)
    geography: Geography = "india"
    demand_summary: str = Field(default="", max_length=4000)
    addressable_market_usd: Decimal | None = Field(default=None, ge=0)
    methodology: str = Field(default="", max_length=2000)
    data_provenance: Provenance = "ai_estimate"
    source_url: str = Field(default="", max_length=1000)


class CompetitorCreate(BaseModel):
    name: str = Field(min_length=2, max_length=200)
    website: str = Field(default="", max_length=500)
    positioning: str = Field(default="", max_length=2000)
    pricing_notes: str = Field(default="", max_length=2000)
    strengths: str = Field(default="", max_length=2000)
    market_gaps: str = Field(default="", max_length=2000)
    differentiation_opportunity: str = Field(default="", max_length=2000)
    source_url: str = Field(default="", max_length=1000)
    data_provenance: Provenance = "verified"


class CompanyCreate(BaseModel):
    name: str = Field(min_length=2, max_length=200)
    website: str = Field(default="", max_length=500)
    industry: str = Field(default="", max_length=120)
    country: str = Field(default="", max_length=80)
    location: str = Field(default="", max_length=160)
    company_size: str = Field(default="", max_length=80)
    icp_fit_notes: str = Field(default="", max_length=2000)
    source_url: str = Field(default="", max_length=1000)
    data_provenance: Provenance = "verified"
    confidence: Confidence = "medium"


class ContactCreate(BaseModel):
    company_id: UUID
    full_name: str = Field(min_length=2, max_length=160)
    role_title: str = Field(default="", max_length=160)
    email: str = Field(default="", max_length=240)
    is_decision_maker: bool = False
    source_url: str = Field(default="", max_length=1000)
    verification_status: VerificationStatus = "unverified"


class OfferCreate(BaseModel):
    package_key: str = Field(default="", max_length=100)
    service_category: ServiceCategory = "other"
    name: str = Field(min_length=2, max_length=200)
    description: str = Field(default="", max_length=2000)
    target_segment: str = Field(default="", max_length=200)
    icp_summary: str = Field(default="", max_length=2000)
    target_industries: list[str] = Field(default_factory=list, max_length=20)
    company_size_fit: str = Field(default="", max_length=200)
    business_problem: str = Field(default="", max_length=2000)
    buying_signals: str = Field(default="", max_length=2000)
    customer_outcomes: str = Field(default="", max_length=2000)
    deliverables: list[str] = Field(default_factory=list, max_length=30)
    exclusions: list[str] = Field(default_factory=list, max_length=30)
    billing_model: BillingModel = "monthly"
    currency: CurrencyCode = "USD"
    price_usd: Decimal = Field(ge=0)
    price_inr: Decimal | None = Field(default=None, ge=0)
    estimated_cost_usd: Decimal = Field(default=Decimal("0"), ge=0)
    infra_cost_usd: Decimal = Field(default=Decimal("0"), ge=0)
    third_party_cost_usd: Decimal = Field(default=Decimal("0"), ge=0)
    target_margin_pct: Decimal = Field(default=Decimal("60"), ge=0, le=100)
    delivery_hours_est: Decimal = Field(default=Decimal("0"), ge=0)
    timeline_weeks: int = Field(default=0, ge=0, le=104)
    payment_milestones: list[PaymentMilestone] = Field(default_factory=list, max_length=10)
    delivery_risks: str = Field(default="", max_length=2000)
    differentiation: str = Field(default="", max_length=2000)
    pricing_status: PricingStatus = "estimate"
    evidence_basis: str = Field(default="", max_length=4000)
    benchmark_sources: list[str] = Field(default_factory=list, max_length=20)
    requires_founder_approval: bool = True

    @model_validator(mode="after")
    def _validate_milestones_and_evidence(self) -> OfferCreate:
        if self.payment_milestones:
            total = sum(m.pct for m in self.payment_milestones)
            if total != Decimal("100"):
                raise ValueError(f"payment_milestones percentages must sum to 100 (got {total}).")
        if self.pricing_status == "validated_market" and not self.evidence_basis.strip():
            raise ValueError("validated_market pricing_status requires non-empty evidence_basis.")
        return self


class OfferPatch(BaseModel):
    name: str | None = Field(default=None, min_length=2, max_length=200)
    description: str | None = Field(default=None, max_length=2000)
    service_category: ServiceCategory | None = None
    currency: CurrencyCode | None = None
    price_usd: Decimal | None = Field(default=None, ge=0)
    price_inr: Decimal | None = Field(default=None, ge=0)
    estimated_cost_usd: Decimal | None = Field(default=None, ge=0)
    infra_cost_usd: Decimal | None = Field(default=None, ge=0)
    third_party_cost_usd: Decimal | None = Field(default=None, ge=0)
    target_margin_pct: Decimal | None = Field(default=None, ge=0, le=100)
    delivery_hours_est: Decimal | None = Field(default=None, ge=0)
    timeline_weeks: int | None = Field(default=None, ge=0, le=104)
    deliverables: list[str] | None = None
    exclusions: list[str] | None = None
    payment_milestones: list[PaymentMilestone] | None = None
    delivery_risks: str | None = None
    differentiation: str | None = None
    pricing_status: PricingStatus | None = None
    evidence_basis: str | None = None
    benchmark_sources: list[str] | None = None
    status: Literal["draft", "active", "retired"] | None = None

    @model_validator(mode="after")
    def _validate_milestones(self) -> OfferPatch:
        if self.payment_milestones:
            total = sum(m.pct for m in self.payment_milestones)
            if total != Decimal("100"):
                raise ValueError(f"payment_milestones percentages must sum to 100 (got {total}).")
        return self


class PipelineCreate(BaseModel):
    title: str = Field(min_length=2, max_length=240)
    stage: PipelineStage = "target_company"
    market_id: UUID | None = None
    company_id: UUID | None = None
    contact_id: UUID | None = None
    offer_id: UUID | None = None
    owner_executive_id: UUID | None = None
    fit_score: int = Field(default=0, ge=0, le=25)
    demand_score: int = Field(default=0, ge=0, le=25)
    budget_score: int = Field(default=0, ge=0, le=25)
    signal_score: int = Field(default=0, ge=0, le=25)
    confidence: Confidence = "medium"
    evidence_summary: str = Field(default="", max_length=4000)
    source_url: str = Field(default="", max_length=1000)
    estimated_value_usd: Decimal | None = Field(default=None, ge=0)
    estimated_cost_usd: Decimal | None = Field(default=None, ge=0)
    recommended_next_action: str = Field(default="", max_length=1000)
    follow_up_date: date | None = None
    is_simulated: bool = False


class PipelinePatch(BaseModel):
    stage: PipelineStage | None = None
    fit_score: int | None = Field(default=None, ge=0, le=25)
    demand_score: int | None = Field(default=None, ge=0, le=25)
    budget_score: int | None = Field(default=None, ge=0, le=25)
    signal_score: int | None = Field(default=None, ge=0, le=25)
    evidence_summary: str | None = None
    source_url: str | None = None
    estimated_value_usd: Decimal | None = Field(default=None, ge=0)
    estimated_cost_usd: Decimal | None = Field(default=None, ge=0)
    recommended_next_action: str | None = None
    follow_up_date: date | None = None
    outcome_notes: str | None = None


class OutreachCreate(BaseModel):
    pipeline_item_id: UUID | None = None
    contact_id: UUID | None = None
    email_account_id: UUID | None = None
    email_thread_id: UUID | None = None
    channel: OutreachChannel = "email"
    subject: str = Field(min_length=2, max_length=240)
    body_text: str = Field(min_length=5, max_length=8000)
    tone: str = Field(default="professional", max_length=40)
    recipient_channel: str = Field(default="", max_length=240)
    follow_up_due_date: date | None = None
    idempotency_key: str = Field(default="", max_length=160)
    is_simulated: bool = False


class RevenueEntryCreate(BaseModel):
    entry_kind: RevenueKind
    pipeline_item_id: UUID | None = None
    company_id: UUID | None = None
    description: str = Field(min_length=2, max_length=240)
    amount_usd: Decimal = Field(ge=0)
    cost_usd: Decimal = Field(default=Decimal("0"), ge=0)
    status: RevenueStatus = "open"
    due_date: date | None = None
    renewal_date: date | None = None
    evidence_ref: str = Field(default="", max_length=500)
    is_simulated: bool = False


class RetentionCreate(BaseModel):
    company_id: UUID
    offer_id: UUID | None = None
    contract_value_usd: Decimal = Field(default=Decimal("0"), ge=0)
    billing_cycle: Literal["monthly", "quarterly", "annual", "milestone"] = "monthly"
    renewal_date: date | None = None
    health_status: Literal["healthy", "at_risk", "expanding", "churned"] = "healthy"
    risk_reason: str = Field(default="", max_length=1000)
    expansion_note: str = Field(default="", max_length=1000)
    evidence_ref: str = Field(default="", max_length=500)
    is_simulated: bool = False


class RetentionPatch(BaseModel):
    health_status: Literal["healthy", "at_risk", "expanding", "churned"] | None = None
    renewal_date: date | None = None
    risk_reason: str | None = None
    expansion_note: str | None = None
    contract_value_usd: Decimal | None = Field(default=None, ge=0)
    evidence_ref: str | None = None


class ProspectEvidenceRefresh(BaseModel):
    evidence_summary: str | None = Field(default=None, max_length=4000)
    analyst_hypothesis: str | None = Field(default=None, max_length=2000)
    source_url: str | None = Field(default=None, max_length=1000)
    growth_signals: str | None = Field(default=None, max_length=2000)
    official_contact_channel: str | None = Field(default=None, max_length=500)
    verified_public_contact: str | None = Field(default=None, max_length=240)
    contact_verification_status: Literal["unverified", "verified", "stale", "none_public"] | None = None
    decision_maker_role: str | None = Field(default=None, max_length=200)
    recommended_offer_key: str | None = Field(default=None, max_length=100)
    recommended_next_action: str | None = Field(default=None, max_length=1000)
    confidence: Confidence | None = None
    evidence_expiry_days: int | None = Field(default=None, ge=7, le=365)
    reason: str = Field(default="Manual evidence refresh", max_length=400)


LostReason = Literal[
    "", "price", "timing", "budget", "missing_capability",
    "competition", "trust", "poor_qualification", "no_response",
]
SalesEventKind = Literal[
    "outreach_drafted", "approval_pending", "outreach_sent",
    "reply_received", "meeting_requested", "meeting_completed",
    "proposal_requested", "proposal_delivered", "negotiation",
    "won", "lost", "no_response",
]


class ProposalCreate(BaseModel):
    company_id: UUID
    pipeline_item_id: UUID | None = None
    offer_id: UUID | None = None
    proposal_group_id: UUID | None = None
    title: str = Field(min_length=3, max_length=240)
    problem_evidence: str = Field(default="", max_length=4000)
    opportunity_summary: str = Field(default="", max_length=4000)
    solution_scope: str = Field(default="", max_length=6000)
    deliverables: list[str] = Field(default_factory=list, max_length=30)
    exclusions: list[str] = Field(default_factory=list, max_length=30)
    timeline_weeks: int | None = Field(default=None, ge=0, le=104)
    milestones: list[dict[str, Any]] = Field(default_factory=list, max_length=15)
    payment_schedule: list[dict[str, Any]] | None = None
    currency: CurrencyCode | None = None
    price_amount: Decimal | None = Field(default=None, ge=0)
    discount_pct: Decimal = Field(default=Decimal("0"), ge=0, le=100)
    labor_cost_usd: Decimal | None = Field(default=None, ge=0)
    infra_cost_usd: Decimal | None = Field(default=None, ge=0)
    third_party_cost_usd: Decimal | None = Field(default=None, ge=0)
    commercial_risks: str = Field(default="", max_length=2000)
    valid_until: date | None = None
    change_summary: str = Field(default="", max_length=500)
    is_simulated: bool = False


class QuotationCreate(BaseModel):
    company_id: UUID
    proposal_id: UUID | None = None
    offer_id: UUID | None = None
    quote_group_id: UUID | None = None
    currency: CurrencyCode = "INR"
    subtotal_amount: Decimal = Field(ge=0)
    discount_pct: Decimal = Field(default=Decimal("0"), ge=0, le=100)
    labor_cost_usd: Decimal = Field(default=Decimal("0"), ge=0)
    infra_cost_usd: Decimal = Field(default=Decimal("0"), ge=0)
    third_party_cost_usd: Decimal = Field(default=Decimal("0"), ge=0)
    payment_milestones: list[dict[str, Any]] = Field(default_factory=list, max_length=10)
    valid_until: date | None = None
    is_simulated: bool = False


class QuotationPricingPatch(BaseModel):
    currency: CurrencyCode | None = None
    subtotal_amount: Decimal | None = Field(default=None, ge=0)
    discount_pct: Decimal | None = Field(default=None, ge=0, le=100)
    labor_cost_usd: Decimal | None = Field(default=None, ge=0)
    infra_cost_usd: Decimal | None = Field(default=None, ge=0)
    third_party_cost_usd: Decimal | None = Field(default=None, ge=0)
    reason: str = Field(default="Pricing or cost updated", max_length=400)


class SalesEventCreate(BaseModel):
    company_id: UUID
    pipeline_item_id: UUID | None = None
    outreach_id: UUID | None = None
    proposal_id: UUID | None = None
    email_thread_id: UUID | None = None
    event_kind: SalesEventKind
    lost_reason: LostReason = ""
    summary: str = Field(min_length=2, max_length=1000)
    customer_response: str = Field(default="", max_length=4000)
    objection_note: str = Field(default="", max_length=2000)
    evidence_ref: str = Field(default="", max_length=500)
    is_simulated: bool = False
