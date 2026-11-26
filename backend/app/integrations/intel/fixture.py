from __future__ import annotations

from datetime import timedelta
from typing import Any

from app.core.config import get_settings
from app.core.time import utc_now
from app.integrations.intel.base import IntelLookup, IntelQuery

_FIXTURES: dict[tuple[str, str], tuple[str, float, str, str]] = {
    ("ip", "198.51.100.10"): (
        "fixture-ip-198-51-100-10",
        0.86,
        "synthetic-fixture-actor",
        "suspicious",
    ),
    ("domain", "bad.example.test"): (
        "fixture-domain-bad-example-test",
        0.92,
        "synthetic-fixture-c2",
        "malicious",
    ),
    ("sha256", "a" * 64): (
        "fixture-sha256-a",
        0.78,
        "synthetic-fixture-malware",
        "malicious",
    ),
}


class FixtureProvider:
    async def lookup(self, query: IntelQuery) -> IntelLookup:
        settings = get_settings()
        fetched_at = utc_now()
        payload = _FIXTURES.get((query.indicator_type, query.value))
        if payload is None:
            return IntelLookup(
                status="not_found",
                provider="fixture",
                fetched_at=fetched_at,
                expires_at=fetched_at + timedelta(seconds=settings.threat_intel_cache_ttl_seconds),
                limitations=("Fixture provider has no record for this indicator.",),
            )
        provider_ref, confidence, attribution, reputation = payload
        raw: dict[str, Any] = {
            "indicator_type": query.indicator_type,
            "value": query.value,
            "provider_ref": provider_ref,
            "confidence": confidence,
            "attribution": attribution,
            "reputation": reputation,
            "data_class": "synthetic_fixture",
        }
        return IntelLookup(
            status="ok",
            provider="fixture",
            provider_ref=provider_ref,
            confidence=confidence,
            attribution=attribution,
            fetched_at=fetched_at,
            expires_at=fetched_at + timedelta(seconds=settings.threat_intel_cache_ttl_seconds),
            raw=raw,
            limitations=(
                "Fixture provider uses synthetic data and is not a live intelligence source.",
            ),
        )
