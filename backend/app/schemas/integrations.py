from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

IntegrationKind = Literal["wazuh", "directory"]
IntegrationMode = Literal["fixture", "live", "disabled", "blocked"]
IntegrationStatus = Literal[
    "connected", "degraded", "disconnected", "blocked", "not_configured", "fixture"
]


class IntegrationStatusView(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    kind: IntegrationKind
    mode: IntegrationMode
    status: IntegrationStatus
    endpoint: str | None
    secret_ref: str | None
    api_version: str | None
    validation_status: str | None
    last_validated_at: datetime | None
    last_sync_at: datetime | None
    last_success_at: datetime | None
    last_error_at: datetime | None
    last_error_code: str | None
    last_error_detail: str | None
    counts: dict[str, Any]
    detail: dict[str, Any]


class IntegrationStatusListResponse(BaseModel):
    items: list[IntegrationStatusView]
    limitations: list[str]


class IntegrationOperationRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    kind: IntegrationKind


class IntegrationOperationResult(BaseModel):
    kind: IntegrationKind
    mode: IntegrationMode
    status: IntegrationStatus
    detail: dict[str, Any]
    counts: dict[str, int] = Field(default_factory=dict)


class FixtureIngestRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    source_name: str = Field(min_length=1, max_length=128)


class FixtureIngestResult(BaseModel):
    source_id: uuid.UUID
    source_name: str
    source_type: Literal["wazuh"]
    data_class: Literal["synthetic_fixture"]
    received: int
    accepted: int
    duplicate: int
    malformed: int
    limitations: list[str]
