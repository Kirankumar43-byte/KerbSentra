from __future__ import annotations

import uuid
from datetime import UTC, datetime, timedelta
from typing import Any

import pytest
from httpx import AsyncClient
from sqlalchemy import func, select

from app.ai.context import build_context
from app.core.db import async_session_factory
from app.core.time import utc_now
from app.models import (
    Alert,
    AuditLog,
    DetectionRule,
    EventSource,
    Evidence,
    Identity,
    Incident,
    InvestigationRun,
    NormalizedEvent,
    RawEvent,
    ResponseExecution,
)
from app.services import quality as quality_service
from tests.conftest import OperatorAccount, bearer_headers, login


async def _headers(client: AsyncClient, account: OperatorAccount) -> dict[str, str]:
    payload = await login(client, account.email, account.password)
    return await bearer_headers(str(payload["access_token"]))


async def _seed_identity_event() -> uuid.UUID:
    async with async_session_factory() as session:
        identity_id = uuid.uuid4()
        session.add(
            Identity(
                id=identity_id,
                source="active_directory",
                normalized_name="phase10-quality-user",
                display_name="Phase 10 Quality User",
                kind="user",
                data_class="synthetic_fixture",
                directory_synced=False,
            )
        )
        source_id = uuid.uuid4()
        session.add(
            EventSource(
                id=source_id,
                name="phase10-quality-source",
                source_type="windows_event_log",
                data_class="synthetic_fixture",
            )
        )
        await session.flush()
        raw_id = uuid.uuid4()
        payload = {"event_id": str(raw_id), "source": "phase10-quality"}
        session.add(
            RawEvent(
                id=raw_id,
                event_source_id=source_id,
                payload=payload,
                payload_sha256="a" * 64,
                idempotency_key=f"phase10-quality-{raw_id}",
                data_class="synthetic_fixture",
                parse_status="accepted",
            )
        )
        await session.flush()
        now = datetime.now(UTC)
        session.add(
            NormalizedEvent(
                id=raw_id,
                raw_event_id=raw_id,
                event_source_id=source_id,
                occurred_at=now - timedelta(minutes=5),
                provider="security",
                event_code="4625",
                action="logon_failure",
                outcome="failure",
                identity_id=identity_id,
                identity_name="Phase 10 Quality User",
                source_ip="192.0.2.70",
                attributes={},
                data_class="synthetic_fixture",
            )
        )
        await session.commit()
        return identity_id


async def _valid_output(identity_id: uuid.UUID) -> dict[str, Any]:
    async with async_session_factory() as session:
        context = await build_context(
            session, subject_type="identity", subject_id=identity_id, focus=None
        )
    refs = context.evidence_catalog
    assert refs, "seed event was not added to the allowlisted context"
    ref = refs[0]
    return {
        "summary": "Stored telemetry was reviewed.",
        "severity_rationale": "The stored event outcome was failure.",
        "evidence": [{"type": ref.type, "id": ref.id}],
        "mitre_mapping": [
            {"technique_id": "T1110", "rationale": "Stored failures align with brute force."}
        ],
        "confidence": 0.4,
        "confidence_basis": "Limited to supplied stored records.",
        "missing_evidence": ["No live directory state was supplied."],
        "investigation_steps": ["Review the stored timeline entry."],
        "recommended_actions": [
            {
                "type": "collect_additional_telemetry",
                "rationale": "Additional telemetry would improve confidence.",
                "evidence_refs": [],
            }
        ],
        "limitations": ["Model-generated explanation; not deterministic evidence."],
    }


async def _seed_run(identity_id: uuid.UUID, response: dict[str, Any] | None) -> uuid.UUID:
    async with async_session_factory() as session:
        context = await build_context(
            session, subject_type="identity", subject_id=identity_id, focus=None
        )
        run = InvestigationRun(
            subject_type="identity",
            subject_id=identity_id,
            status="completed" if response is not None else "invalid_output",
            request_sha256=context.request_sha256,
            provider="ollama",
            model_name="quality-test",
            context_schema_version=context.request_payload["context_schema_version"],
            output_schema_version="phase8-output-v1",
            response=response,
            finished_at=utc_now(),
        )
        session.add(run)
        await session.commit()
        return run.id


async def _object_counts() -> tuple[int, int, int, int, int, int]:
    async with async_session_factory() as session:
        events = await session.scalar(select(func.count()).select_from(NormalizedEvent))
        evidence = await session.scalar(select(func.count()).select_from(Evidence))
        alerts = await session.scalar(select(func.count()).select_from(Alert))
        incidents = await session.scalar(select(func.count()).select_from(Incident))
        rules = await session.scalar(select(func.count()).select_from(DetectionRule))
        responses = await session.scalar(select(func.count()).select_from(ResponseExecution))
    return (
        int(events or 0),
        int(evidence or 0),
        int(alerts or 0),
        int(incidents or 0),
        int(rules or 0),
        int(responses or 0),
    )


async def test_missing_evidence_produces_recommendations_without_invented_events(
    monkeypatch: pytest.MonkeyPatch, super_admin: OperatorAccount, client: AsyncClient
) -> None:
    monkeypatch.setattr(quality_service.settings, "ai_enabled", True)
    identity_id = await _seed_identity_event()
    output = await _valid_output(identity_id)
    output["recommended_actions"][0]["evidence_refs"] = [str(uuid.uuid4())]
    run_id = await _seed_run(identity_id, output)
    before = await _object_counts()
    headers = await _headers(client, super_admin)

    response = await client.post(f"/api/v1/investigations/{run_id}/quality-checks", headers=headers)

    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "needs_review"
    codes = {item["code"]: item["passed"] for item in body["checks"]}
    assert codes["explicit_missing_evidence"] is True
    assert codes["no_invented_events"] is False
    assert "verify_evidence_references" in body["recommendations"]
    assert await _object_counts() == before


async def test_invalid_output_and_disabled_ai_have_explicit_statuses(
    monkeypatch: pytest.MonkeyPatch, super_admin: OperatorAccount, client: AsyncClient
) -> None:
    monkeypatch.setattr(quality_service.settings, "ai_enabled", True)
    identity_id = await _seed_identity_event()
    invalid_run = await _seed_run(identity_id, {"summary": "incomplete"})
    headers = await _headers(client, super_admin)

    invalid = await client.post(
        f"/api/v1/investigations/{invalid_run}/quality-checks", headers=headers
    )
    assert invalid.status_code == 200
    assert invalid.json()["status"] == "invalid_output"

    monkeypatch.setattr(quality_service.settings, "ai_enabled", False)
    valid_run = await _seed_run(identity_id, await _valid_output(identity_id))
    disabled = await client.post(
        f"/api/v1/investigations/{valid_run}/quality-checks", headers=headers
    )
    assert disabled.status_code == 200
    assert disabled.json()["status"] == "unavailable"


async def test_quality_write_denial_is_audited(
    monkeypatch: pytest.MonkeyPatch, soc_viewer: OperatorAccount, client: AsyncClient
) -> None:
    monkeypatch.setattr(quality_service.settings, "ai_enabled", True)
    identity_id = await _seed_identity_event()
    run_id = await _seed_run(identity_id, await _valid_output(identity_id))
    headers = await _headers(client, soc_viewer)

    response = await client.post(f"/api/v1/investigations/{run_id}/quality-checks", headers=headers)

    assert response.status_code == 403
    assert response.json()["error"]["code"] == "authz.function_denied"
    async with async_session_factory() as session:
        result = await session.execute(
            select(AuditLog.action).where(AuditLog.action == "quality.invoke_denied")
        )
        assert result.scalars().first() == "quality.invoke_denied"
