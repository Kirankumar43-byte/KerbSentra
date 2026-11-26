from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel

from app.schemas.ingestion import DataClass, SourceType


class TelemetrySourceHealthView(BaseModel):
    id: uuid.UUID
    event_source_id: uuid.UUID
    source_name: str
    source_type: SourceType
    data_class: DataClass
    checked_at: datetime
    status: Literal["active", "degraded", "no_data"]
    last_event_at: datetime | None
    lag_seconds: float | None
    clock_skew_seconds: float | None
    events_received: int
    detail: dict[str, Any]


class TelemetrySearchView(BaseModel):
    status: Literal["disabled"]
    detail: str


class TelemetryHealthResponse(BaseModel):
    sources: list[TelemetrySourceHealthView]
    search: TelemetrySearchView
    limitations: list[str]


class TelemetryGapView(BaseModel):
    gap_type: Literal["no_data", "degraded", "stale", "no_source_configured"]
    source_name: str | None
    source_type: SourceType
    detail: str
    observed_at: datetime | None = None


class TelemetryGapsResponse(BaseModel):
    gaps: list[TelemetryGapView]
    limitations: list[str]
