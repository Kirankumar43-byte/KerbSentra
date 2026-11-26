from __future__ import annotations

import base64
import json
import uuid
from datetime import timedelta
from typing import Any

import pytest
from httpx import AsyncClient
from sqlalchemy import select

import app.core.rate_limit as rate_limit
from app.core.config import get_settings
from app.core.db import async_session_factory
from app.core.errors import AppError
from app.core.time import utc_now
from app.models import DetectionRule, DetectionVersion
from app.schemas.detections import ReplayRequest
from app.services import detections as detection_service
from app.services import evidence as evidence_service
from app.services.normalization import canonical_json_bytes
from tests.conftest import OperatorAccount
from tests.test_phase9_incidents_evidence_response import (
    _create_incident,
    _headers,
    _seed_alert_event,
)
from tests.test_phase11_failure_paths import _collector_headers


def _event(event_id: str, *, padding: str = "") -> dict[str, Any]:
    event_data: dict[str, Any] = {}
    if padding:
        event_data["Padding"] = padding
    return {
        "event_id": event_id,
        "recorded_at": utc_now().isoformat(),
        "payload": {
            "provider": "Microsoft-Windows-Security-Auditing",
            "event_id": 4624,
            "event_data": event_data,
        },
    }


def _batch(
    prefix: str,
    *,
    count: int = 1,
    padding: str = "",
    events: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    return {
        "source_name": f"phase11-limits-{prefix}",
        "source_type": "windows_event_log",
        "data_class": "synthetic_fixture",
        "events": events
        if events is not None
        else [_event(f"{prefix}-{index}", padding=padding) for index in range(max(count, 1))],
    }


def _encoded_body(batch: dict[str, Any]) -> bytes:
    return json.dumps(batch, separators=(",", ":"), ensure_ascii=True).encode("utf-8")


def _body_at_size(prefix: str, size: int) -> bytes:
    low, high = 0, size
    while low <= high:
        middle = (low + high) // 2
        body = _encoded_body(_batch(prefix, padding="x" * middle))
        actual = len(body)
        if actual == size:
            return body
        if actual < size:
            low = middle + 1
        else:
            high = middle - 1
    raise AssertionError(f"could not construct a request body of exactly {size} bytes")


def _event_at_canonical_size(prefix: str, size: int) -> dict[str, Any]:
    low, high = 0, size
    while low <= high:
        middle = (low + high) // 2
        event = _event(prefix, padding="x" * middle)
        actual = len(canonical_json_bytes(event))
        if actual == size:
            return event
        if actual < size:
            low = middle + 1
        else:
            high = middle - 1
    raise AssertionError(f"could not construct an event of exactly {size} canonical bytes")


async def _replay(actor_id: uuid.UUID, payload: ReplayRequest) -> None:
    async with async_session_factory() as session:
        await detection_service.replay(session, payload, actor_id=actor_id, actor_ip="192.0.2.10")


def _expect_code(exc: Any, code: str) -> None:
    assert isinstance(exc.value, AppError)
    assert exc.value.code == code


def test_configured_large_batch_boundaries_are_documented() -> None:
    settings = get_settings()
    assert settings.ingestion_max_batch_events == 500
    assert settings.ingestion_max_body_bytes == 2_000_000
    assert settings.detection_max_replay_events == 5_000
    assert settings.detection_max_replay_rules == 50
    assert settings.detection_max_replay_hours == 168


async def test_login_rate_limit_boundary_is_exact(
    client: AsyncClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    limit = get_settings().login_rate_limit_attempts
    monkeypatch.setattr(rate_limit.settings, "login_rate_limit_attempts", limit)
    await rate_limit.reset_rate_limiter()
    try:
        for index in range(limit):
            response = await client.post(
                "/api/v1/auth/login",
                json={
                    "email": f"phase11-limit-{index}@example.com",
                    "password": "WrongPassword1!",
                },
            )
            assert response.status_code == 401
        blocked = await client.post(
            "/api/v1/auth/login",
            json={"email": "phase11-limit-final@example.com", "password": "WrongPassword1!"},
        )
        assert blocked.status_code == 429
        assert blocked.json()["error"]["code"] == "auth.rate_limited"
        assert blocked.headers["Retry-After"]
    finally:
        await rate_limit.reset_rate_limiter()


async def test_ingestion_batch_event_count_boundaries(client: AsyncClient) -> None:
    limit = get_settings().ingestion_max_batch_events
    for count, expected_status in (
        (limit - 1, 201),
        (limit, 201),
        (limit + 1, 413),
    ):
        headers = {
            **_collector_headers(),
            "X-Idempotency-Key": f"phase11-limit-batch-{count}",
        }
        response = await client.post(
            "/api/v1/ingestion/events",
            headers=headers,
            json=_batch(f"batch-{count}", count=count),
        )
        assert response.status_code == expected_status, (count, response.text)
        if expected_status == 413:
            assert response.json()["error"]["code"] == "ingestion.batch_too_large"
        else:
            assert response.json()["accepted"] == count


async def test_ingestion_body_byte_boundaries(client: AsyncClient) -> None:
    limit = get_settings().ingestion_max_body_bytes
    for suffix, target, expected_status in (
        ("below", limit - 1, 201),
        ("at", limit, 201),
        ("above", limit + 1, 413),
    ):
        headers = {**_collector_headers(), "Content-Type": "application/json"}
        response = await client.post(
            "/api/v1/ingestion/events",
            headers=headers,
            content=_body_at_size(f"bytes-{suffix}", target),
        )
        assert response.status_code == expected_status, (suffix, response.text)
        if expected_status == 413:
            assert response.json()["error"]["code"] == "ingestion.body_too_large"
        else:
            assert response.json()["malformed"] == 1


async def test_ingestion_event_payload_byte_boundaries(client: AsyncClient) -> None:
    limit = get_settings().ingestion_max_event_bytes
    for suffix, target, expected_status in (
        ("below", limit - 1, "accepted"),
        ("at", limit, "accepted"),
        ("above", limit + 1, "malformed"),
    ):
        response = await client.post(
            "/api/v1/ingestion/events",
            headers={**_collector_headers(), "X-Idempotency-Key": f"phase11-event-{suffix}"},
            json=_batch(
                f"event-{suffix}", events=[_event_at_canonical_size(f"event-{suffix}", target)]
            ),
        )
        assert response.status_code == 201, response.text
        assert response.json()["items"][0]["status"] == expected_status


async def test_detection_replay_event_and_range_boundaries(
    super_admin: OperatorAccount,
) -> None:
    settings = get_settings()
    actor_id = uuid.UUID(super_admin.id)
    now = utc_now()
    for hours, expected_code in (
        (settings.detection_max_replay_hours - 1, None),
        (settings.detection_max_replay_hours, None),
        (settings.detection_max_replay_hours + 1, "detection.range_too_large"),
    ):
        payload = ReplayRequest(
            start=now - timedelta(hours=hours),
            end=now,
            limit=1,
        )
        if expected_code is None:
            await _replay(actor_id, payload)
        else:
            with pytest.raises(AppError) as exc:
                await _replay(actor_id, payload)
            _expect_code(exc, expected_code)

    for limit, expected_code in (
        (settings.detection_max_replay_events - 1, None),
        (settings.detection_max_replay_events, None),
        (settings.detection_max_replay_events + 1, "detection.limit_too_large"),
    ):
        payload = ReplayRequest(
            start=now - timedelta(hours=1),
            end=now,
            limit=limit,
        )
        if expected_code is None:
            await _replay(actor_id, payload)
        else:
            with pytest.raises(AppError) as exc:
                await _replay(actor_id, payload)
            _expect_code(exc, expected_code)


async def test_detection_replay_rule_count_boundary_is_exact(
    super_admin: OperatorAccount, monkeypatch: pytest.MonkeyPatch
) -> None:
    async with async_session_factory() as session:
        rule_count = len(
            (
                await session.scalars(
                    select(DetectionVersion.id)
                    .join(DetectionRule, DetectionRule.id == DetectionVersion.rule_id)
                    .where(DetectionVersion.enabled.is_(True), DetectionRule.status == "active")
                )
            ).all()
        )
    assert rule_count > 0
    actor_id = uuid.UUID(super_admin.id)
    now = utc_now()
    payload = ReplayRequest(start=now - timedelta(hours=1), end=now, limit=1)

    for max_rules, expected_code in (
        (rule_count + 1, None),
        (rule_count, None),
        (rule_count - 1, "detection.too_many_rules"),
    ):
        monkeypatch.setattr(detection_service.settings, "detection_max_replay_rules", max_rules)
        if expected_code is None:
            await _replay(actor_id, payload)
        else:
            with pytest.raises(AppError) as exc:
                await _replay(actor_id, payload)
            _expect_code(exc, expected_code)


async def test_evidence_upload_exact_size_cap(
    client: AsyncClient,
    super_admin: OperatorAccount,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(evidence_service.settings, "evidence_max_upload_bytes", 1_024)
    headers = await _headers(client, super_admin)
    alert_id, _event_id, _identity_id = await _seed_alert_event()
    incident_id = await _create_incident(client, headers, alert_id)

    at_cap = await client.post(
        f"/api/v1/incidents/{incident_id}/evidence",
        headers=headers,
        json={
            "content_base64": base64.b64encode(b"a" * 1_024).decode("ascii"),
            "filename": "at-cap.txt",
            "mime_type": "text/plain",
            "data_class": "synthetic_fixture",
        },
    )
    assert at_cap.status_code == 201, at_cap.text
    assert at_cap.json()["byte_size"] == 1_024

    above_cap = await client.post(
        f"/api/v1/incidents/{incident_id}/evidence",
        headers=headers,
        json={
            "content_base64": base64.b64encode(b"a" * 1_025).decode("ascii"),
            "filename": "above-cap.txt",
            "mime_type": "text/plain",
            "data_class": "synthetic_fixture",
        },
    )
    assert above_cap.status_code == 413
    assert above_cap.json()["error"]["code"] == "evidence.too_large"
