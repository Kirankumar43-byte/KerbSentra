from __future__ import annotations

from datetime import timedelta
from typing import Any

import pytest
from httpx import AsyncClient
from sqlalchemy import func, select

from app.core.db import async_session_factory
from app.core.time import utc_now
from app.models import AuditLog, ThreatEnrichment, ThreatIndicator
from app.services import intel as intel_service
from tests.conftest import OperatorAccount, bearer_headers, login


class StubProvider:
    def __init__(self, status: str) -> None:
        self.status = status

    async def lookup(self, query: Any) -> intel_service.IntelLookup:
        from app.integrations.intel import IntelLookup

        return IntelLookup(
            status=self.status,
            provider="http",
            limitations=["Configured provider did not return a usable response."],
        )


async def _headers(client: AsyncClient, account: OperatorAccount) -> dict[str, str]:
    payload = await login(client, account.email, account.password)
    return await bearer_headers(str(payload["access_token"]))


async def _counts() -> tuple[int, int]:
    async with async_session_factory() as session:
        indicators = await session.scalar(select(func.count()).select_from(ThreatIndicator))
        enrichments = await session.scalar(select(func.count()).select_from(ThreatEnrichment))
    return int(indicators or 0), int(enrichments or 0)


async def _audit_actions() -> list[str]:
    async with async_session_factory() as session:
        result = await session.execute(select(AuditLog.action).order_by(AuditLog.created_at))
        return list(result.scalars().all())


async def test_no_provider_returns_empty_result_and_stores_nothing(
    client: AsyncClient, super_admin: OperatorAccount, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(intel_service.settings, "threat_intel_provider", "")
    headers = await _headers(client, super_admin)
    before = await _counts()

    response = await client.post(
        "/api/v1/intel/enrich",
        headers=headers,
        json={"indicator_type": "domain", "value": "bad.example.test"},
    )

    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "not_configured"
    assert body["indicator"] is None
    assert body["enrichments"] == []
    assert any("No threat intelligence provider" in item for item in body["limitations"])
    assert await _counts() == before
    assert "intel.enrich_not_configured" in await _audit_actions()


async def test_fixture_provider_enriches_and_expiry_hides_stale_rows(
    client: AsyncClient, super_admin: OperatorAccount, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(intel_service.settings, "threat_intel_provider", "fixture")
    headers = await _headers(client, super_admin)

    response = await client.post(
        "/api/v1/intel/enrich",
        headers=headers,
        json={"indicator_type": "ip", "value": "198.51.100.10"},
    )

    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ok"
    assert body["indicator"]["indicator_type"] == "ip"
    assert body["indicator"]["data_class"] == "synthetic_fixture"
    assert body["enrichments"][0]["provider"] == "fixture"
    assert body["enrichments"][0]["reputation"] == "suspicious"
    assert "raw" not in body
    assert "provider_ref" in body["enrichments"][0]

    indicator_id = body["indicator"]["id"]
    detail = await client.get(f"/api/v1/intel/indicators/{indicator_id}", headers=headers)
    assert detail.status_code == 200
    assert len(detail.json()["enrichments"]) == 1

    async with async_session_factory() as session:
        enrichment = await session.scalar(select(ThreatEnrichment))
        assert enrichment is not None
        enrichment.expires_at = utc_now() - timedelta(seconds=1)
        await session.commit()

    stale = await client.get(f"/api/v1/intel/indicators/{indicator_id}", headers=headers)
    assert stale.status_code == 200
    assert stale.json()["enrichments"] == []


async def test_invalid_and_ssrf_style_indicators_are_rejected(
    client: AsyncClient, super_admin: OperatorAccount
) -> None:
    headers = await _headers(client, super_admin)
    cases = [
        {"indicator_type": "url", "value": "bad.example.test"},
        {"indicator_type": "domain", "value": "http://127.0.0.1/latest/meta-data"},
        {"indicator_type": "sha256", "value": "not-a-hash"},
        {"indicator_type": "ip", "value": "999.999.999.999"},
    ]
    for payload in cases:
        response = await client.post("/api/v1/intel/enrich", headers=headers, json=payload)
        assert response.status_code == 422, response.text


async def test_provider_failure_does_not_leak_secret_or_body(
    client: AsyncClient, super_admin: OperatorAccount, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(intel_service.settings, "threat_intel_provider", "http")
    monkeypatch.setattr(
        intel_service.settings,
        "threat_intel_api_key",
        intel_service.settings.threat_intel_api_key.__class__("DO_NOT_LEAK"),
    )
    monkeypatch.setattr(
        intel_service, "build_provider", lambda _settings: StubProvider("unavailable")
    )
    headers = await _headers(client, super_admin)
    before = await _counts()

    response = await client.post(
        "/api/v1/intel/enrich",
        headers=headers,
        json={"indicator_type": "sha256", "value": "b" * 64},
    )

    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "unavailable"
    assert body["indicator"] is None
    assert "DO_NOT_LEAK" not in response.text
    assert "provider body" not in response.text
    assert await _counts() == before
    assert "intel.enrich_failed" in await _audit_actions()


async def test_intel_write_denial_is_audited(
    client: AsyncClient, soc_viewer: OperatorAccount
) -> None:
    headers = await _headers(client, soc_viewer)
    response = await client.post(
        "/api/v1/intel/enrich",
        headers=headers,
        json={"indicator_type": "ip", "value": "192.0.2.10"},
    )
    assert response.status_code == 403
    assert response.json()["error"]["code"] == "authz.function_denied"
    assert "intel.enrich_denied" in await _audit_actions()
