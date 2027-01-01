"""Pydantic schemas for Eldrion Growth, Market Intelligence & Revenue Pipeline."""

from __future__ import annotations

from datetime import date
from decimal import Decimal
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, Field

Geography = Literal["india", "international", "global"]
Provenance = Literal["verified", "user_provided", "ai_estimate"]
Confidence = Literal["high", "medium", "low"]
VerificationStatus = Literal["unverified", "verified", "stale", "invalid"]
BillingModel = Literal["one_time", "monthly", "annual", "retainer", "milestone"]
PipelineStage = Literal[
    "market", "industry", "target_company", "contact",
    "qualified_lead", "opportunity", "proposal", "negotiation", "won", "lost",
]
OutreachChannel = Literal["email", "linkedin", "call_script", "proposal"]
RevenueKind = Literal["booked", "invoiced", "collected", "renewal"]
RevenueStatus = Literal["open", "partial", "paid", "overdue", "renewed", "churned"]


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
    name: str = Field(min_length=2, max_length=200)
    description: str = Field(default="", max_length=2000)
    target_segment: str = Field(default="", max_length=200)
    billing_model: BillingModel = "monthly"
    price_usd: Decimal = Field(ge=0)
    estimated_cost_usd: Decimal = Field(default=Decimal("0"), ge=0)
    target_margin_pct: Decimal = Field(default=Decimal("60"), ge=0, le=100)
    delivery_hours_est: Decimal = Field(default=Decimal("0"), ge=0)
    evidence_basis: str = Field(default="", max_length=2000)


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
    channel: OutreachChannel = "email"
    subject: str = Field(min_length=2, max_length=240)
    body_text: str = Field(min_length=5, max_length=8000)
    tone: str = Field(default="professional", max_length=40)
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
