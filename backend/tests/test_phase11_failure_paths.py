from __future__ import annotations

import base64
import json
import uuid
from datetime import timedelta
from pathlib import Path
from typing import Any

import pytest
from httpx import AsyncClient
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

import app.core.rate_limit as rate_limit
from app.ai.provider import AIProviderUnavailableError
from app.core.db import async_session_factory, get_session
from app.core.time import utc_now
from app.main import app
from app.models import (
    AuditLog,
    EventSource,
    InvestigationRun,
    ResponseApproval,
    ResponseExecution,
    TelemetryHealth,
)
from app.services import ai_investigation as ai_service
from app.services import evidence as evidence_service
from app.services import response_simulation as response_service
from tests.conftest import OperatorAccount, create_operator
from tests.test_phase8_ai_investigations import _enable_ai, _seed_identity_event
from tests.test_phase9_incidents_evidence_response import (
    _create_incident,
    _headers,
    _playbook_id,
    _seed_alert_event,
)


class _FailingRedis:
    async def incr(self, _key: str) -> int:
        raise ConnectionError("redis unavailable")


def _collector_headers() -> dict[str, str]:
    from app.core.config import get_settings

    return {"X-Collector-Token": get_settings().ingestion_shared_secret.get_secret_value()}


def _batch(events: list[dict[str, Any]]) -> dict[str, Any]:
    return {
        "source_name": "phase11-failure-paths",
        "source_type": "windows_event_log",
        "data_class": "synthetic_fixture",
        "events": events,
    }


async def _audit_actions() -> list[str]:
    async with async_session_factory() as session:
        result = await session.execute(select(AuditLog.action))
        return list(result.scalars().all())


async def _seed_health() -> None:
    async with async_session_factory() as session:
        source = EventSource(
            name="phase11-health",
            source_type="windows_event_log",
            data_class="synthetic_fixture",
        )
        session.add(source)
        await session.flush()
        session.add(
            TelemetryHealth(
                event_source_id=source.id,
                status="active",
                last_event_at=utc_now(),
                events_received=10,
                detail={"phase": "phase11"},
            )
        )
        await session.commit()


async def _new_approval(
    client: AsyncClient,
    requester: OperatorAccount,
    *,
    playbook_key: str = "disable-account-simulation",
) -> tuple[str, str]:
    headers = await _headers(client, requester)
    alert_id, _event_id, _identity_id = await _seed_alert_event()
    incident_id = await _create_incident(client, headers, alert_id)
    playbook_id = await _playbook_id(client, headers, playbook_key)
    created = await client.post(
        "/api/v1/response/requests",
        headers=headers,
        json={
            "incident_id": incident_id,
            "playbook_id": playbook_id,
            "target_type": "identity",
            "target_identifier": "phase11-user",
            "environment_name": "local-simulation",
            "reason": "Phase 11 response verification",
        },
    )
    assert created.status_code == 201, created.text
    return str(created.json()["id"]), incident_id


async def test_malformed_logs_and_clock_skew_are_explicit(client: AsyncClient) -> None:
    response = await client.post(
        "/api/v1/ingestion/events",
        headers=_collector_headers(),
        json=_batch(
            [
                {"event_id": "missing-envelope", "payload": {"event_id": 4624}},
                {
                    "event_id": "future-event",
                    "recorded_at": (utc_now() + timedelta(days=2)).isoformat(),
                    "payload": {
                        "provider": "Microsoft-Windows-Security-Auditing",
                        "event_id": 4624,
                        "event_data": {},
                    },
                },
            ]
        ),
    )
    assert response.status_code == 201, response.text
    body = response.json()
    assert body["accepted"] == 0
    assert body["malformed"] == 2
    assert all(item["status"] == "malformed" for item in body["items"])
    assert "clock skew" in body["items"][1]["detail"].lower()


async def test_timezone_offsets_are_normalized_without_clock_skew(
    client: AsyncClient,
) -> None:
    occurred = utc_now() - timedelta(minutes=3)
    payload = {
        "event_id": str(uuid.uuid4()),
        "recorded_at": occurred.astimezone().isoformat(),
        "payload": {
            "provider": "Microsoft-Windows-Security-Auditing",
            "event_id": 4624,
            "event_data": {},
        },
    }
    response = await client.post(
        "/api/v1/ingestion/events",
        headers=_collector_headers(),
        json=_batch([payload]),
    )
    assert response.status_code == 201, response.text
    assert response.json()["accepted"] == 1


async def test_missing_telemetry_is_not_a_clean_coverage_pass(
    client: AsyncClient, super_admin: OperatorAccount
) -> None:
    await _seed_health()
    headers = await _headers(client, super_admin)
    initial = await client.get("/api/v1/coverage", headers=headers)
    assert initial.status_code == 200
    initial_missing = initial.json()["categories"]["missing_telemetry"]

    async with async_session_factory() as session:
        source = await session.scalar(
            select(EventSource).where(EventSource.name == "phase11-health")
        )
        assert source is not None
        health = await session.scalar(
            select(TelemetryHealth).where(TelemetryHealth.event_source_id == source.id)
        )
        assert health is not None
        health.status = "no_data"
        await session.commit()

    degraded = await client.get("/api/v1/coverage", headers=headers)
    assert degraded.status_code == 200
    assert degraded.json()["categories"]["missing_telemetry"] > initial_missing


async def test_model_down_is_persisted_without_ai_output(
    client: AsyncClient,
    super_admin: OperatorAccount,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    headers = await _headers(client, super_admin)
    identity_id, _event_id = await _seed_identity_event()
    await _enable_ai(client, headers, monkeypatch)

    def unavailable(_configuration: Any) -> Any:
        class Provider:
            async def generate(self, _request: Any) -> str:
                raise AIProviderUnavailableError("model offline")

        return Provider()

    monkeypatch.setattr(ai_service, "get_provider", unavailable)
    response = await client.post(
        "/api/v1/investigations",
        headers=headers,
        json={"subject_type": "identity", "subject_id": str(identity_id)},
    )
    assert response.status_code == 503
    assert response.json()["error"]["code"] == "ai.unavailable"
    assert "model offline" not in response.text
    async with async_session_factory() as session:
        run = await session.scalars(
            select(InvestigationRun).order_by(InvestigationRun.created_at.desc())
        )
        latest = run.first()
        assert latest is not None
        assert latest.status == "unavailable"
        assert latest.response is None


async def test_redis_down_simulation_fails_closed(
    client: AsyncClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(rate_limit.settings, "rate_limit_backend", "redis")
    monkeypatch.setattr(rate_limit, "get_redis", lambda: _FailingRedis())
    await rate_limit.close_rate_limiter()
    try:
        response = await client.post(
            "/api/v1/auth/login",
            json={"email": "redis-down@example.com", "password": "CorrectHorseBatteryStaple1!"},
        )
    finally:
        await rate_limit.close_rate_limiter()
    assert response.status_code == 503
    assert response.json()["error"]["code"] == "security.control_unavailable"
    assert "redis unavailable" not in response.text


async def test_database_down_simulation_returns_generic_503(
    client: AsyncClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    from sqlalchemy.exc import OperationalError

    async def failing_session() -> Any:
        raise OperationalError("SELECT 1", {}, Exception("database down"))
        yield

    monkeypatch.setitem(app.dependency_overrides, get_session, failing_session)
    try:
        response = await client.get("/api/v1/auth/me")
    finally:
        app.dependency_overrides.pop(get_session, None)
    assert response.status_code == 503
    assert response.json()["error"]["code"] == "service_unavailable"
    assert "database down" not in response.text


def test_opensearch_down_is_not_applicable_without_an_opensearch_component() -> None:
    app_dir = Path(__file__).parents[1] / "app"
    matches = [path for path in app_dir.rglob("*") if "opensearch" in path.name.lower()]
    assert matches == []


async def test_response_self_approval_self_execution_replay_and_unauthorized(
    client: AsyncClient,
    soc_admin: OperatorAccount,
    super_admin: OperatorAccount,
    soc_viewer: OperatorAccount,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(rate_limit.settings, "login_rate_limit_attempts", 20)
    await rate_limit.reset_rate_limiter()
    executor = await create_operator(
        email="phase11-executor@example.com",
        password="CorrectHorseBatteryStaple5!",
        role="SOC Administrator",
        display_name="Phase 11 Executor",
    )
    approval_id, _incident_id = await _new_approval(client, soc_admin)
    requester_headers = await _headers(client, soc_admin)
    approver_headers = await _headers(client, super_admin)
    executor_headers = await _headers(client, executor)

    self_approval = await client.post(
        f"/api/v1/response/requests/{approval_id}/decision",
        headers=requester_headers,
        json={"decision": "approve"},
    )
    assert self_approval.status_code == 403
    assert self_approval.json()["error"]["code"] == "response.self_approval"
    assert "response.self_approval_rejected" in await _audit_actions()

    unauthorized = await client.post(
        f"/api/v1/response/requests/{approval_id}/decision",
        headers=await _headers(client, soc_viewer),
        json={"decision": "approve"},
    )
    assert unauthorized.status_code == 403
    assert unauthorized.json()["error"]["code"] == "authz.function_denied"

    approved = await client.post(
        f"/api/v1/response/requests/{approval_id}/decision",
        headers=approver_headers,
        json={"decision": "approve"},
    )
    assert approved.status_code == 200, approved.text

    replay_decision = await client.post(
        f"/api/v1/response/requests/{approval_id}/decision",
        headers=approver_headers,
        json={"decision": "approve"},
    )
    assert replay_decision.status_code == 409
    assert replay_decision.json()["error"]["code"] == "response.not_pending"

    self_execution = await client.post(
        f"/api/v1/response/requests/{approval_id}/execute",
        headers=requester_headers,
    )
    assert self_execution.status_code == 403
    assert self_execution.json()["error"]["code"] == "response.self_approval"
    assert "response.self_execution_rejected" in await _audit_actions()

    executed = await client.post(
        f"/api/v1/response/requests/{approval_id}/execute",
        headers=executor_headers,
    )
    assert executed.status_code == 201, executed.text

    replay = await client.post(
        f"/api/v1/response/requests/{approval_id}/execute",
        headers=executor_headers,
    )
    assert replay.status_code == 409
    assert replay.json()["error"]["code"] == "response.already_executed"


async def test_response_expiry_and_unique_race_are_graceful(
    client: AsyncClient,
    soc_admin: OperatorAccount,
    super_admin: OperatorAccount,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(rate_limit.settings, "login_rate_limit_attempts", 20)
    await rate_limit.reset_rate_limiter()
    approval_id, incident_id = await _new_approval(client, soc_admin)
    async with async_session_factory() as session:
        approval = await session.get(ResponseApproval, uuid.UUID(approval_id))
        assert approval is not None
        approval.expires_at = utc_now() - timedelta(seconds=1)
        await session.commit()
    expired = await client.post(
        f"/api/v1/response/requests/{approval_id}/decision",
        headers=await _headers(client, super_admin),
        json={"decision": "approve"},
    )
    assert expired.status_code == 409
    assert expired.json()["error"]["code"] == "response.expired"

    requester_headers = await _headers(client, soc_admin)
    playbook_id = await _playbook_id(client, requester_headers, "disable-account-simulation")
    created = await client.post(
        "/api/v1/response/requests",
        headers=requester_headers,
        json={
            "incident_id": incident_id,
            "playbook_id": playbook_id,
            "target_type": "identity",
            "target_identifier": "phase11-user",
            "environment_name": "local-simulation",
            "reason": "Phase 11 conflict verification",
        },
    )
    assert created.status_code == 201, created.text
    approval_id = str(created.json()["id"])
    monkeypatch.setattr(response_service.settings, "response_approval_ttl_seconds", 900)
    approved = await client.post(
        f"/api/v1/response/requests/{approval_id}/decision",
        headers=await _headers(client, super_admin),
        json={"decision": "approve"},
    )
    assert approved.status_code == 200, approved.text

    from sqlalchemy.ext.asyncio import AsyncSession

    original_flush = AsyncSession.flush

    async def conflicting_flush(self: AsyncSession, *args: Any, **kwargs: Any) -> None:
        if any(isinstance(item, ResponseExecution) for item in self.new):
            raise IntegrityError("INSERT INTO response_executions", {}, Exception("unique race"))
        await original_flush(self, *args, **kwargs)

    monkeypatch.setattr(AsyncSession, "flush", conflicting_flush)
    conflict = await client.post(
        f"/api/v1/response/requests/{approval_id}/execute",
        headers=await _headers(client, await _admin_operator()),
    )
    assert conflict.status_code == 409
    assert conflict.json()["error"]["code"] == "response.conflict"
    assert "response.conflict" in await _audit_actions()


async def _admin_operator() -> OperatorAccount:
    return await create_operator(
        email=f"phase11-conflict-{uuid.uuid4().hex[:8]}@example.com",
        password="CorrectHorseBatteryStaple6!",
        role="SOC Administrator",
        display_name="Phase 11 Conflict Executor",
    )


async def test_evidence_mime_traversal_and_download_denial(
    client: AsyncClient, super_admin: OperatorAccount
) -> None:
    headers = await _headers(client, super_admin)
    alert_id, _event_id, _identity_id = await _seed_alert_event()
    incident_id = await _create_incident(client, headers, alert_id)
    content = b"synthetic evidence"

    wrong_mime = await client.post(
        f"/api/v1/incidents/{incident_id}/evidence",
        headers=headers,
        json={
            "content_base64": base64.b64encode(content).decode("ascii"),
            "filename": "capture.log",
            "mime_type": "application/x-msdownload",
            "data_class": "synthetic_fixture",
        },
    )
    assert wrong_mime.status_code == 400
    assert wrong_mime.json()["error"]["code"] == "evidence.invalid_file_type"

    with pytest.raises(Exception) as traversal:
        evidence_service._validate_upload("../escape.txt", "text/plain", 1)
    assert getattr(traversal.value, "code", None) == "evidence.invalid_filename"

    uploaded = await client.post(
        f"/api/v1/incidents/{incident_id}/evidence",
        headers=headers,
        json={
            "content_base64": base64.b64encode(content).decode("ascii"),
            "filename": "capture.txt",
            "mime_type": "text/plain",
            "data_class": "synthetic_fixture",
        },
    )
    assert uploaded.status_code == 201, uploaded.text
    evidence_id = uploaded.json()["id"]
    path = evidence_service.settings.evidence_storage_path / f"{evidence_id}.txt"
    path.unlink(missing_ok=True)

    denied = await client.get(f"/api/v1/evidence/{evidence_id}/download", headers=headers)
    assert denied.status_code == 404
    assert denied.json()["error"]["code"] == "authz.not_found"
    async with async_session_factory() as session:
        result = await session.execute(
            select(AuditLog.context).where(AuditLog.action == "evidence.download_denied")
        )
        contexts = [dict(row) for row in result.scalars().all()]
    assert contexts
    assert all("content_base64" not in str(context) for context in contexts)


async def test_intel_provider_unavailable_is_labeled_and_not_raw(
    client: AsyncClient, soc_analyst: OperatorAccount, monkeypatch: pytest.MonkeyPatch
) -> None:
    from app.integrations.intel.base import IntelLookup
    from app.services import intel as intel_service

    class UnavailableProvider:
        async def lookup(self, _query: Any) -> IntelLookup:
            return IntelLookup(
                status="unavailable",
                provider="http",
                limitations=("Configured provider target is not allowed.",),
            )

    monkeypatch.setattr(intel_service, "build_provider", lambda _settings: UnavailableProvider())
    headers = await _headers(client, soc_analyst)
    response = await client.post(
        "/api/v1/intel/enrich",
        headers=headers,
        json={"indicator_type": "ip", "value": "192.0.2.44"},
    )
    assert response.status_code == 200, response.text
    assert response.json()["status"] == "unavailable"
    assert "provider target" in json.dumps(response.json()["limitations"])
