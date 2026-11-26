from __future__ import annotations

import json
from datetime import timedelta
from pathlib import Path
from typing import Any

from httpx import AsyncClient

from app.core.config import get_settings
from app.core.db import async_session_factory
from app.core.time import utc_now
from app.models import EventSource, TelemetryHealth
from tests.conftest import OperatorAccount, bearer_headers, login

settings = get_settings()
FIXTURES = Path(__file__).parent / "fixtures"


async def _headers(client: AsyncClient, account: OperatorAccount) -> dict[str, str]:
    body = await login(client, account.email, account.password)
    return await bearer_headers(str(body["access_token"]))


async def _ingest_sysmon(client: AsyncClient) -> None:
    value = json.loads((FIXTURES / "sysmon_process_create.json").read_text(encoding="utf-8"))
    value["event_id"] = "telemetry-sysmon-event"
    value["recorded_at"] = utc_now().isoformat()
    payload: dict[str, Any] = {
        "source_name": "lab-win-02-telemetry",
        "source_type": "sysmon",
        "data_class": "synthetic_fixture",
        "events": [value],
    }
    response = await client.post(
        "/api/v1/ingestion/events",
        headers={
            "X-Collector-Token": settings.ingestion_shared_secret.get_secret_value(),
            "Idempotency-Key": "telemetry-sysmon-batch",
        },
        json=payload,
    )
    assert response.status_code == 201
    assert response.json()["accepted"] == 1


async def test_empty_telemetry_reports_no_sources_and_explicit_limitations(
    client: AsyncClient, super_admin: OperatorAccount
) -> None:
    headers = await _headers(client, super_admin)
    health = await client.get("/api/v1/telemetry/health", headers=headers)
    assert health.status_code == 200
    body = health.json()
    assert body["sources"] == []
    assert body["search"]["status"] == "disabled"
    assert any("does not prove agent liveness" in item for item in body["limitations"])

    gaps = await client.get("/api/v1/telemetry/gaps", headers=headers)
    assert gaps.status_code == 200
    gap_body = gaps.json()
    assert {gap["gap_type"] for gap in gap_body["gaps"]} == {"no_source_configured"}
    assert {gap["source_type"] for gap in gap_body["gaps"]} == {
        "windows_event_log",
        "sysmon",
        "wazuh",
    }


async def test_accepted_batch_updates_telemetry_health_and_available_gaps(
    client: AsyncClient, super_admin: OperatorAccount
) -> None:
    await _ingest_sysmon(client)
    headers = await _headers(client, super_admin)

    health = await client.get("/api/v1/telemetry/health", headers=headers)
    assert health.status_code == 200
    sources = health.json()["sources"]
    assert len(sources) == 1
    source = sources[0]
    assert source["source_name"] == "lab-win-02-telemetry"
    assert source["source_type"] == "sysmon"
    assert source["status"] == "active"
    assert source["last_event_at"] is not None
    assert source["events_received"] == 1
    assert source["detail"] == {"accepted": 1, "duplicate": 0, "malformed": 0}

    gaps = await client.get("/api/v1/telemetry/gaps", headers=headers)
    assert gaps.status_code == 200
    gap_types = {gap["source_type"]: gap["gap_type"] for gap in gaps.json()["gaps"]}
    assert gap_types["windows_event_log"] == "no_source_configured"
    assert gap_types["wazuh"] == "no_source_configured"
    assert "sysmon" not in gap_types


async def test_stale_health_is_reported_as_a_gap(
    client: AsyncClient, super_admin: OperatorAccount
) -> None:
    now = utc_now()
    async with async_session_factory() as session:
        source = EventSource(
            name="lab-win-02-stale",
            source_type="sysmon",
            data_class="synthetic_fixture",
            enabled=True,
        )
        session.add(source)
        await session.flush()
        session.add(
            TelemetryHealth(
                event_source_id=source.id,
                status="active",
                last_event_at=now - timedelta(hours=2),
                lag_seconds=7200,
                clock_skew_seconds=None,
                events_received=1,
                detail={"accepted": 1, "duplicate": 0, "malformed": 0},
                checked_at=now,
            )
        )
        await session.commit()

    headers = await _headers(client, super_admin)
    gaps = await client.get("/api/v1/telemetry/gaps", headers=headers)
    assert gaps.status_code == 200
    stale = [gap for gap in gaps.json()["gaps"] if gap["gap_type"] == "stale"]
    assert len(stale) == 1
    assert stale[0]["source_name"] == "lab-win-02-stale"
    assert stale[0]["source_type"] == "sysmon"
