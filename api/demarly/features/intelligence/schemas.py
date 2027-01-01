"""Pydantic schemas for Eldrion Scoped Intelligence Core."""

from __future__ import annotations

from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, Field

Provenance = Literal["verified", "user_provided", "agent_suggestion", "approved_decision"]
Confidence = Literal["high", "medium", "low"]
MemoryScope = Literal["personal", "company"]
ShareResourceType = Literal["kb_page", "memory"]


class MemoryCreate(BaseModel):
    title: str = Field(min_length=1, max_length=240)
    body: str = Field(min_length=1, max_length=20_000)
    provenance: Provenance = "user_provided"
    confidence: Confidence | None = None
    tags: list[str] = Field(default_factory=list, max_length=20)
    source_page_id: UUID | None = None
    source_task_id: UUID | None = None
    source_ref: str | None = Field(default=None, max_length=1000)


class MemoryPatch(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=240)
    body: str | None = Field(default=None, min_length=1, max_length=20_000)
    provenance: Provenance | None = None
    confidence: Confidence | None = None
    tags: list[str] | None = Field(default=None, max_length=20)
    source_ref: str | None = Field(default=None, max_length=1000)


class MemoryOut(BaseModel):
    id: UUID
    public_id: str
    scope: MemoryScope
    provenance: Provenance
    confidence: Confidence | None
    title: str
    body: str
    tags: list[str]
    source_page_id: UUID | None
    source_task_id: UUID | None
    source_ref: str | None
    verified_by: UUID | None
    verified_at: datetime | None
    created_at: datetime
    updated_at: datetime


class ProvenancePatch(BaseModel):
    provenance: Provenance
    confidence: Confidence | None = None
    source_ref: str | None = Field(default=None, max_length=1000)


class ShareCreate(BaseModel):
    target_tenant_id: UUID
    resource_type: ShareResourceType
    resource_id: UUID
    reason: str = Field(default="", max_length=500)
    expires_at: datetime | None = None


class ShareOut(BaseModel):
    id: UUID
    source_tenant_id: UUID
    source_tenant_name: str
    source_tenant_kind: str
    target_tenant_id: UUID
    target_tenant_name: str
    target_tenant_kind: str
    resource_type: ShareResourceType
    resource_id: UUID
    resource_title: str
    direction: Literal["outbound", "inbound"]
    mode: Literal["read"]
    reason: str
    expires_at: datetime | None
    revoked_at: datetime | None
    created_at: datetime


class IntelHit(BaseModel):
    source_type: Literal["kb_record", "memory", "shared_kb_page", "shared_memory"]
    resource_id: str
    citation_id: str | None = None
    title: str
    snippet: str
    provenance: Provenance
    source_ref: str | None = None
    shared: bool = False
    shared_from_kind: str | None = None
    shared_from_name: str | None = None


class SearchResponse(BaseModel):
    query: str
    include_shared: bool
    hits: list[IntelHit]


class ContextRequest(BaseModel):
    query: str = Field(min_length=1, max_length=500)
    limit: int = Field(default=6, ge=1, le=20)
    max_chars: int = Field(default=6000, ge=256, le=24_000)
    include_shared: bool = False


class ContextBundle(BaseModel):
    tenant_id: UUID
    query: str
    include_shared: bool
    item_count: int
    provenance_summary: dict[str, int]
    context_text: str
    sources: list[IntelHit]
