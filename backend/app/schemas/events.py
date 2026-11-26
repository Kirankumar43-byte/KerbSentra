from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict

from app.schemas.ingestion import DataClass, SourceType


class NormalizedEventView(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    raw_event_id: uuid.UUID
    event_source_id: uuid.UUID
    source_name: str
    source_type: SourceType
    data_class: DataClass
    occurred_at: datetime
    ingested_at: datetime
    clock_skew_seconds: float | None
    provider: str
    event_code: str
    action: str
    outcome: Literal["success", "failure", "unknown"]
    identity_name: str | None
    target_identity_name: str | None
    asset_name: str | None
    source_ip: str | None
    session_ref: str | None
    mitre_technique: str | None
    attributes: dict[str, Any]


class RawEventReference(BaseModel):
    id: uuid.UUID
    event_source_id: uuid.UUID
    parse_status: Literal["accepted", "duplicate", "malformed"]
    payload_sha256: str
    received_at: datetime
    source_timestamp: datetime | None


class RawEventView(RawEventReference):
    model_config = ConfigDict(from_attributes=True)

    data_class: DataClass
    payload: dict[str, Any]


class EventDetailView(BaseModel):
    event: NormalizedEventView
    raw_event: RawEventReference


class EventListResponse(BaseModel):
    items: list[NormalizedEventView]
    next_cursor: str | None = None
