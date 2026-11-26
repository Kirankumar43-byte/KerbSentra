from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Any, Literal, Protocol

from app.core.config import Settings

IndicatorType = Literal["ip", "domain", "sha256"]
IntelStatus = Literal[
    "ok", "not_configured", "unavailable", "invalid_output", "not_found", "expired"
]


@dataclass(frozen=True)
class IntelQuery:
    indicator_type: IndicatorType
    value: str


@dataclass(frozen=True)
class IntelLookup:
    status: IntelStatus
    provider: Literal["fixture", "http"] | None = None
    provider_ref: str | None = None
    confidence: float | None = None
    attribution: str | None = None
    fetched_at: datetime | None = None
    expires_at: datetime | None = None
    raw: dict[str, Any] | None = None
    limitations: tuple[str, ...] = ()


class IntelProvider(Protocol):
    async def lookup(self, query: IntelQuery) -> IntelLookup: ...


def build_provider(settings: Settings) -> IntelProvider | None:
    from app.integrations.intel.fixture import FixtureProvider
    from app.integrations.intel.http import HttpProvider

    if settings.threat_intel_provider == "fixture":
        return FixtureProvider()
    if settings.threat_intel_provider == "http":
        return HttpProvider(settings)
    return None
