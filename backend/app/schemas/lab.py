from __future__ import annotations

import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

LabAuthorizationStatus = Literal["active", "expired", "revoked"]
LabSourceType = Literal["windows_event_log", "sysmon", "wazuh"]


class LabScope(BaseModel):
    model_config = ConfigDict(extra="forbid")

    domains: list[str] = Field(default_factory=list, max_length=50)
    hosts: list[str] = Field(default_factory=list, max_length=100)
    source_types: list[LabSourceType] = Field(default_factory=list[LabSourceType], max_length=3)


class LabAuthorizationCreateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    lab_name: str = Field(min_length=2, max_length=128)
    scope: LabScope
    authorized_by: str = Field(min_length=2, max_length=256)
    starts_at: datetime
    expires_at: datetime
    notes: str | None = Field(default=None, max_length=2_000)


class LabAuthorizationView(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    lab_name: str
    status: LabAuthorizationStatus
    scope: LabScope
    authorized_by: str
    approved_by_user_id: uuid.UUID | None
    starts_at: datetime
    expires_at: datetime
    revoked_at: datetime | None
    notes: str | None
    created_at: datetime
    is_current: bool


class LabAuthorizationListResponse(BaseModel):
    items: list[LabAuthorizationView]


class LabStatusView(BaseModel):
    current_authorization: LabAuthorizationView | None
    lab_live_ingestion_allowed: bool
    limitations: list[str]
