from __future__ import annotations

import json
from datetime import UTC, timedelta, timezone
from pathlib import Path
from typing import Any, Literal

import pytest
from httpx import AsyncClient
from sqlalchemy import text

from app.api.v1 import ingestion as ingestion_route
from app.core.config import get_settings
from app.core.db import async_session_factory
from app.core.time import utc_now
from app.services import ingestion as ingestion_service
from tests.conftest import OperatorAccount, bearer_headers, login

settings = get_settings()
FIXTURES = Path(__file__).parent / "fixtures"


def _fixture(name: str, *, event_id: str, recorded_at: str) -> dict[str, Any]:
    value = json.loads((FIXTURES / name).read_text(encoding="utf-8"))
    value["event_id"] = event_id
    value["recorded_at"] = recorded_at
    return value


def _batch(
    *,
    source_name: str,
    source_type: str,
    events: list[dict[str, Any]],
) -> dict[str, Any]:
    return {
        "source_name": source_name,
        "source_type": source_type,
        "data_class": "synthetic_fixture",
        "events": events,
    }


def _collector_headers(
    *,
    secret: str | None = None,
    idempotency_key: str | None = None,
) -> dict[str, str]:
    headers = {
        "X-Collector-Token": secret
        if secret is not None
        else settings.ingestion_shared_secret.get_secret_value()
    }
    if idempotency_key is not None:
        headers["Idempotency-Key"] = idempotency_key
    return headers


async def _table_count(table: Literal["normalized_events", "raw_events", "event_sources"]) -> int:
    if table == "normalized_events":
        statement = text("SELECT COUNT(*) FROM normalized_events")
    elif table == "raw_events":
        statement = text("SELECT COUNT(*) FROM raw_events")
    else:
        statement = text("SELECT COUNT(*) FROM event_sources")
    async with async_session_factory() as session:
        result = await session.execute(statement)
        return int(result.scalar_one())


async def _raw_statuses() -> list[str]:
    async with async_session_factory() as session:
        result = await session.execute(text("SELECT parse_status FROM raw_events"))
        return list(result.scalars().all())


async def _admin_headers(client: AsyncClient, account: OperatorAccount) -> dict[str, str]:
    body = await login(client, account.email, account.password)
    return await bearer_headers(str(body["access_token"]))


async def test_windows_security_batch_is_normalized_stored_and_readable(
    client: AsyncClient, super_admin: OperatorAccount
) -> None:
    source_name = "lab-win-01-security"
    recorded_at = (utc_now() - timedelta(seconds=30)).isoformat()
    event = _fixture(
        "windows_security_4624.json",
        event_id="win-security-4624-0001",
        recorded_at=recorded_at,
    )
    response = await client.post(
        "/api/v1/ingestion/events",
        headers=_collector_headers(idempotency_key="windows-batch-1"),
        json=_batch(
            source_name=source_name,
            source_type="windows_event_log",
            events=[event],
        ),
    )
    assert response.status_code == 201
    body = response.json()
    assert body["source_name"] == source_name
    assert body["source_type"] == "windows_event_log"
    assert body["data_class"] == "synthetic_fixture"
    assert (body["received"], body["accepted"], body["duplicate"], body["malformed"]) == (
        1,
        1,
        0,
        0,
    )
    item = body["items"][0]
    assert item["status"] == "accepted"
    assert item["normalized_event_id"]

    headers = await _admin_headers(client, super_admin)
    listed = await client.get(
        "/api/v1/events",
        headers=headers,
        params={"source_name": source_name, "data_class": "synthetic_fixture"},
    )
    assert listed.status_code == 200
    events = listed.json()["items"]
    assert len(events) == 1
    stored = events[0]
    assert stored["source_type"] == "windows_event_log"
    assert stored["action"] == "logon"
    assert stored["outcome"] == "success"
    assert stored["provider"] == "security"
    assert stored["event_code"] == "4624"
    assert stored["identity_name"] == "LAB\\Administrator"
    assert stored["asset_name"] == "LAB-WIN-01"
    assert stored["source_ip"] == "192.0.2.10"
    assert "Password" not in stored["attributes"]
    assert "must-not-be-normalized" not in json.dumps(stored["attributes"])

    detail = await client.get(f"/api/v1/events/{stored['id']}", headers=headers)
    assert detail.status_code == 200
    assert detail.json()["raw_event"]["parse_status"] == "accepted"

    raw = await client.get(f"/api/v1/events/{stored['id']}/raw", headers=headers)
    assert raw.status_code == 200
    assert raw.json()["payload"]["payload"]["event_data"]["Password"] == "must-not-be-normalized"
    assert raw.json()["data_class"] == "synthetic_fixture"


async def test_duplicate_batch_replays_without_new_rows_and_conflicts_on_changed_payload(
    client: AsyncClient,
) -> None:
    source_name = "lab-win-01-security-duplicates"
    recorded_at = utc_now().isoformat()
    payload = _batch(
        source_name=source_name,
        source_type="windows_event_log",
        events=[
            _fixture(
                "windows_security_4624.json",
                event_id="win-security-4624-duplicate",
                recorded_at=recorded_at,
            )
        ],
    )
    headers = _collector_headers(idempotency_key="windows-batch-duplicate")
    first = await client.post("/api/v1/ingestion/events", headers=headers, json=payload)
    assert first.status_code == 201
    first_item = first.json()["items"][0]

    replay = await client.post("/api/v1/ingestion/events", headers=headers, json=payload)
    assert replay.status_code == 201
    replay_body = replay.json()
    assert (replay_body["accepted"], replay_body["duplicate"], replay_body["malformed"]) == (
        0,
        1,
        0,
    )
    replay_item = replay_body["items"][0]
    assert replay_item["status"] == "duplicate"
    assert replay_item["raw_event_id"] == first_item["raw_event_id"]
    assert await _table_count("raw_events") == 1
    assert await _table_count("normalized_events") == 1

    changed = json.loads(json.dumps(payload))
    changed["events"][0]["payload"]["event_data"]["IpAddress"] = "192.0.2.99"
    conflict = await client.post("/api/v1/ingestion/events", headers=headers, json=changed)
    assert conflict.status_code == 409
    assert conflict.json()["error"]["code"] == "ingestion.idempotency_conflict"
    assert await _table_count("raw_events") == 1


async def test_malformed_events_are_retained_without_normalized_rows(
    client: AsyncClient, super_admin: OperatorAccount
) -> None:
    source_name = "lab-win-01-malformed"
    now = utc_now().isoformat()
    events: list[dict[str, Any]] = [
        {"event_id": "missing-envelope", "payload": {"event_id": 4624}},
        _fixture(
            "windows_security_4624.json",
            event_id="unsupported-id",
            recorded_at=now,
        ),
        {
            "event_id": "clock-skew",
            "recorded_at": (utc_now() + timedelta(days=2)).isoformat(),
            "payload": {
                "provider": "Microsoft-Windows-Security-Auditing",
                "event_id": 4624,
                "event_data": {},
            },
        },
    ]
    events[1]["payload"]["event_id"] = 9999
    response = await client.post(
        "/api/v1/ingestion/events",
        headers=_collector_headers(idempotency_key="malformed-batch"),
        json=_batch(
            source_name=source_name,
            source_type="windows_event_log",
            events=events,
        ),
    )
    assert response.status_code == 201
    body = response.json()
    assert (body["accepted"], body["duplicate"], body["malformed"]) == (0, 0, 3)
    assert [item["status"] for item in body["items"]] == ["malformed"] * 3
    assert await _table_count("normalized_events") == 0
    assert await _table_count("raw_events") == 3
    assert await _raw_statuses() == ["malformed"] * 3
    assert "clock skew" in body["items"][2]["detail"].lower()

    headers = await _admin_headers(client, super_admin)
    health = await client.get("/api/v1/telemetry/health", headers=headers)
    assert health.status_code == 200
    source_health = health.json()["sources"][0]
    assert source_health["status"] == "degraded"
    assert source_health["events_received"] == 3
    assert source_health["detail"] == {"accepted": 0, "duplicate": 0, "malformed": 3}

    gaps = await client.get("/api/v1/telemetry/gaps", headers=headers)
    assert gaps.status_code == 200
    assert any(gap["gap_type"] == "degraded" for gap in gaps.json()["gaps"])


async def test_sysmon_batch_maps_process_creation(client: AsyncClient) -> None:
    response = await client.post(
        "/api/v1/ingestion/events",
        headers=_collector_headers(idempotency_key="sysmon-batch"),
        json=_batch(
            source_name="lab-win-02-sysmon",
            source_type="sysmon",
            events=[
                _fixture(
                    "sysmon_process_create.json",
                    event_id="sysmon-process-create-0001",
                    recorded_at=utc_now().isoformat(),
                )
            ],
        ),
    )
    assert response.status_code == 201
    assert response.json()["accepted"] == 1

    async with async_session_factory() as session:
        result = await session.execute(
            text(
                "SELECT provider, event_code, action, identity_name, asset_name, "
                "session_ref, attributes FROM normalized_events"
            )
        )
        row = result.one()
    assert row[0] == "sysmon"
    assert row[1] == "1"
    assert row[2] == "process_created"
    assert row[3] == "LAB\\svc_backup"
    assert row[4] == "LAB-WIN-02"
    assert row[5] == "{aaaaaaaa-bbbb-cccc-dddd-eeeeeeeeeeee}"
    assert row[6]["command_line"] == "powershell.exe -NoProfile -EncodedCommand example"
    assert row[6]["parent_image"] == "C:\\Windows\\System32\\svchost.exe"


async def test_wazuh_alert_offset_timestamp_is_normalized_to_utc(client: AsyncClient) -> None:
    occurred = utc_now() - timedelta(minutes=3)
    offset_timestamp = occurred.astimezone(timezone(timedelta(hours=2))).isoformat()
    response = await client.post(
        "/api/v1/ingestion/events",
        headers=_collector_headers(idempotency_key="wazuh-batch"),
        json=_batch(
            source_name="lab-win-01-wazuh",
            source_type="wazuh",
            events=[
                _fixture(
                    "wazuh_alert.json",
                    event_id="wazuh-alert-0001",
                    recorded_at=offset_timestamp,
                )
            ],
        ),
    )
    assert response.status_code == 201
    assert response.json()["accepted"] == 1

    async with async_session_factory() as session:
        result = await session.execute(
            text(
                "SELECT occurred_at, event_code, action, identity_name, source_ip, "
                "mitre_technique, attributes FROM normalized_events"
            )
        )
        row = result.one()
    assert row[0].tzinfo is not None
    assert row[0].astimezone(UTC) == occurred.astimezone(UTC)
    assert row[1] == "1002"
    assert row[2] == "wazuh_alert"
    assert row[3] == "LAB\\svc_backup"
    assert str(row[4]) == "198.51.100.7"
    assert row[5] == "T1078"
    assert row[6]["rule_level"] == 5
    assert row[6]["dstuser"] == "LAB\\svc_backup"


async def test_ingestion_rejects_missing_wrong_and_operator_credentials(
    client: AsyncClient, super_admin: OperatorAccount
) -> None:
    payload = _batch(
        source_name="unauthorized-source",
        source_type="windows_event_log",
        events=[
            _fixture(
                "windows_security_4624.json",
                event_id="unauthorized-event",
                recorded_at=utc_now().isoformat(),
            )
        ],
    )
    missing = await client.post("/api/v1/ingestion/events", json=payload)
    assert missing.status_code == 401
    assert missing.headers["WWW-Authenticate"] == "Collector"
    assert missing.json()["error"]["code"] == "collector.unauthorized"

    wrong = await client.post(
        "/api/v1/ingestion/events",
        headers=_collector_headers(secret="wrong-secret"),
        json=payload,
    )
    assert wrong.status_code == 401
    assert wrong.json()["error"]["code"] == "collector.unauthorized"

    admin_headers = await _admin_headers(client, super_admin)
    operator = await client.post(
        "/api/v1/ingestion/events",
        headers=admin_headers,
        json=payload,
    )
    assert operator.status_code == 401
    assert operator.json()["error"]["code"] == "collector.unauthorized"
    assert await _table_count("event_sources") == 0


async def test_pagination_and_filters_return_stable_pages(
    client: AsyncClient, super_admin: OperatorAccount
) -> None:
    source_name = "lab-win-01-pagination"
    base = utc_now() - timedelta(minutes=10)
    events = []
    for index in range(3):
        events.append(
            _fixture(
                "sysmon_process_create.json",
                event_id=f"sysmon-page-{index}",
                recorded_at=(base + timedelta(seconds=index)).isoformat(),
            )
        )
    response = await client.post(
        "/api/v1/ingestion/events",
        headers=_collector_headers(idempotency_key="pagination-batch"),
        json=_batch(
            source_name=source_name,
            source_type="sysmon",
            events=events,
        ),
    )
    assert response.status_code == 201
    assert response.json()["accepted"] == 3

    headers = await _admin_headers(client, super_admin)
    first = await client.get(
        "/api/v1/events",
        headers=headers,
        params={"source_name": source_name, "limit": 2},
    )
    assert first.status_code == 200
    first_body = first.json()
    assert len(first_body["items"]) == 2
    assert first_body["next_cursor"]
    assert [item["identity_name"] for item in first_body["items"]] == [
        "LAB\\svc_backup",
        "LAB\\svc_backup",
    ]

    second = await client.get(
        "/api/v1/events",
        headers=headers,
        params={"source_name": source_name, "limit": 2, "cursor": first_body["next_cursor"]},
    )
    assert second.status_code == 200
    second_body = second.json()
    assert len(second_body["items"]) == 1
    assert second_body["next_cursor"] is None

    filtered = await client.get(
        "/api/v1/events",
        headers=headers,
        params={"source_name": source_name, "event_code": "1", "outcome": "unknown"},
    )
    assert filtered.status_code == 200
    assert len(filtered.json()["items"]) == 3


async def test_ingestion_rejects_oversized_request_body(
    client: AsyncClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(ingestion_route.settings, "ingestion_max_body_bytes", 512)
    payload = _batch(
        source_name="oversized-body-source",
        source_type="windows_event_log",
        events=[
            _fixture(
                "windows_security_4624.json",
                event_id="oversized-body-event",
                recorded_at=utc_now().isoformat(),
            )
        ],
    )
    response = await client.post(
        "/api/v1/ingestion/events",
        headers={**_collector_headers(), "Content-Type": "application/json"},
        content=json.dumps(payload),
    )
    assert response.status_code == 413
    assert response.json()["error"]["code"] == "ingestion.body_too_large"
    assert await _table_count("event_sources") == 0


async def test_ingestion_rejects_batch_larger_than_limit(
    client: AsyncClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(ingestion_service.settings, "ingestion_max_batch_events", 1)
    payload = _batch(
        source_name="oversized-batch-source",
        source_type="windows_event_log",
        events=[
            _fixture(
                "windows_security_4624.json",
                event_id=f"oversized-batch-event-{index}",
                recorded_at=utc_now().isoformat(),
            )
            for index in range(2)
        ],
    )
    response = await client.post(
        "/api/v1/ingestion/events", headers=_collector_headers(), json=payload
    )
    assert response.status_code == 413
    assert response.json()["error"]["code"] == "ingestion.batch_too_large"
    assert await _table_count("raw_events") == 0
    assert await _table_count("normalized_events") == 0


async def test_ingestion_rate_limits_repeated_batches(
    client: AsyncClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(ingestion_service.settings, "ingestion_rate_limit_attempts", 1)
    payload = _batch(
        source_name="rate-limited-source",
        source_type="windows_event_log",
        events=[
            _fixture(
                "windows_security_4624.json",
                event_id="rate-limited-event",
                recorded_at=utc_now().isoformat(),
            )
        ],
    )
    first = await client.post(
        "/api/v1/ingestion/events", headers=_collector_headers(), json=payload
    )
    assert first.status_code == 201
    second = await client.post(
        "/api/v1/ingestion/events", headers=_collector_headers(), json=payload
    )
    assert second.status_code == 429
    assert second.json()["error"]["code"] == "ingestion.rate_limited"
    assert second.headers["Retry-After"] == str(
        ingestion_service.settings.ingestion_rate_limit_window_seconds
    )
