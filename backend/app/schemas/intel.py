from __future__ import annotations

import ipaddress
import re
import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

IndicatorType = Literal["ip", "domain", "sha256"]
IntelProviderName = Literal["fixture", "http"]
IntelResultStatus = Literal[
    "ok", "not_configured", "unavailable", "invalid_output", "not_found", "expired"
]
IntelEnrichmentStatus = Literal["active", "invalid_output", "unavailable"]


class IntelStatusResponse(BaseModel):
    provider: Literal["", "fixture", "http"]
    configured: bool
    provider_state: Literal["not_configured", "fixture", "http"]
    cache_ttl_seconds: int
    max_indicators: int
    limitations: list[str] = Field(default_factory=list[str])


class IntelEnrichRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    indicator_type: IndicatorType
    value: str = Field(min_length=1, max_length=255)

    @field_validator("value")
    @classmethod
    def normalize_value(cls, value: str) -> str:
        cleaned = " ".join(value.split())
        if not cleaned or any(character.isspace() for character in cleaned):
            raise ValueError("indicator value must be a single token")
        if any(character in cleaned for character in "/?#\\@"):
            raise ValueError("indicator value contains unsupported characters")
        return cleaned

    @model_validator(mode="after")
    def validate_indicator_value(self) -> IntelEnrichRequest:
        if self.indicator_type == "sha256":
            if not re.fullmatch(r"[0-9a-fA-F]{64}", self.value):
                raise ValueError("sha256 indicators must be 64 hexadecimal characters")
            self.value = self.value.lower()
        elif self.indicator_type == "ip":
            try:
                parsed = ipaddress.ip_address(self.value)
            except ValueError as exc:
                raise ValueError("ip indicators must be valid IPv4 or IPv6 addresses") from exc
            self.value = str(parsed)
        elif not re.fullmatch(r"[A-Za-z0-9.-]{1,253}", self.value) or ".." in self.value:
            raise ValueError("domain indicators must be valid host names")
        return self


class IntelEnrichmentView(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    indicator_id: uuid.UUID
    provider: IntelProviderName
    provider_ref: str | None = None
    fetched_at: datetime
    expires_at: datetime
    confidence: float | None = None
    attribution: str | None = None
    reputation: str | None = None
    status: IntelEnrichmentStatus


class IntelIndicatorView(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    indicator_type: IndicatorType
    value: str
    first_seen_at: datetime
    data_class: Literal["lab_live", "synthetic_fixture", "demo"]


class IntelEnrichResponse(BaseModel):
    indicator: IntelIndicatorView | None = None
    enrichments: list[IntelEnrichmentView] = Field(default_factory=list[IntelEnrichmentView])
    status: IntelResultStatus
    limitations: list[str] = Field(default_factory=list[str])


class IntelIndicatorListResponse(BaseModel):
    items: list[IntelIndicatorView]
    next_cursor: str | None = None
    limitations: list[str] = Field(default_factory=list[str])


class IntelIndicatorDetailResponse(BaseModel):
    indicator: IntelIndicatorView
    enrichments: list[IntelEnrichmentView]
    limitations: list[str] = Field(default_factory=list[str])
