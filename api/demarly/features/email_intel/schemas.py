"""Pydantic schemas for Eldrion Unified Personal & Company Email Intelligence."""

from __future__ import annotations

from datetime import date
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, Field

EmailProvider = Literal["gmail", "outlook", "local_test"]
EmailTone = Literal["professional", "formal", "friendly", "concise", "technical", "client_facing", "academic"]
FollowupStatus = Literal["open", "drafted", "completed", "cancelled"]


class AccountConnectIn(BaseModel):
    provider: EmailProvider
    address: str = Field(min_length=3, max_length=240)
    display_name: str = Field(default="", max_length=160)
    scopes: list[str] = Field(default_factory=lambda: ["mail.read", "mail.send"], max_length=15)
    oauth_token: str | None = Field(default=None, max_length=4000)


class MessageIngestIn(BaseModel):
    account_id: UUID
    provider_thread_id: str = Field(min_length=1, max_length=200)
    provider_message_id: str = Field(min_length=1, max_length=200)
    sender: str = Field(min_length=2, max_length=240)
    recipients: list[str] = Field(default_factory=list, max_length=30)
    subject: str = Field(min_length=1, max_length=500)
    body_text: str = Field(default="", max_length=50000)


class DraftCreateIn(BaseModel):
    account_id: UUID
    thread_id: UUID | None = None
    recipient: str = Field(min_length=3, max_length=240)
    subject: str = Field(min_length=1, max_length=500)
    tone: EmailTone = "professional"
    custom_note: str = Field(default="", max_length=4000)
    body_text: str | None = Field(default=None, max_length=20000)
    idempotency_key: str | None = Field(default=None, max_length=120)


class DraftPatchIn(BaseModel):
    subject: str | None = Field(default=None, max_length=500)
    body_text: str | None = Field(default=None, max_length=20000)
    tone: EmailTone | None = None


class FollowupCreateIn(BaseModel):
    account_id: UUID
    thread_id: UUID
    promised_action: str = Field(min_length=2, max_length=500)
    due_date: date


class FollowupPatchIn(BaseModel):
    status: FollowupStatus


class OAuthCallbackIn(BaseModel):
    code: str = Field(min_length=1, max_length=2000)
    state: str = Field(min_length=10, max_length=200)
    address: str = Field(default="", max_length=240)
