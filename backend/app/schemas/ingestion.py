from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

DataClass = Literal["lab_live", "synthetic_fixture", "demo"]
SourceType = Literal["windows_event_log", "sysmon", "wazuh"]


class IngestionEventEnvelope(BaseModel):
    model_config = ConfigDict(extra="forbid")

    event_id: str = Field(min_length=1, max_length=255)
    idempotency_key: str | None = Field(default=None, min_length=1, max_length=255)
    recorded_at: datetime
    payload: dict[str, Any]


class IngestionBatchRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    source_name: str = Field(min_length=1, max_length=128)
    source_type: SourceType
    data_class: DataClass
    events: list[dict[str, Any]] = Field(min_length=1)


class IngestionResultItem(BaseModel):
    event_id: str
    status: Literal["accepted", "duplicate", "malformed"]
    raw_event_id: uuid.UUID
    normalized_event_id: uuid.UUID | None = None
    detail: str | None = None


class IngestionBatchResponse(BaseModel):
    source_id: uuid.UUID
    source_name: str
    source_type: SourceType
    data_class: DataClass
    received: int
    accepted: int
    duplicate: int
    malformed: int
    items: list[IngestionResultItem]
