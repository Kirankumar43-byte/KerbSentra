from __future__ import annotations

import uuid
from datetime import UTC, datetime, timedelta

from httpx import AsyncClient
from sqlalchemy import select

from app.core.db import async_session_factory
from app.core.time import utc_now
from app.models import (
    Alert,
    AlertFeedback,
    AuditLog,
    DetectionFeedbackReview,
    DetectionRule,
    DetectionVersion,
    EventSource,
    TelemetryHealth,
)
from tests.conftest import OperatorAccount, bearer_headers, login


async def _headers(client: AsyncClient, account: OperatorAccount) -> dict[str, str]:
    payload = await login(client, account.email, account.password)
    return await bearer_headers(str(payload["access_token"]))


async def _seed_health(*, status: str = "active") -> None:
    async with async_session_factory() as session:
        for index, source_type in enumerate(("windows_event_log", "sysmon"), start=1):
            source = EventSource(
                name=f"phase10-{source_type}",
                source_type=source_type,
                data_class="synthetic_fixture",
            )
            session.add(source)
            await session.flush()
            session.add(
                TelemetryHealth(
                    event_source_id=source.id,
                    status=status,
                    last_event_at=utc_now() - timedelta(seconds=index),
                    events_received=10,
                    detail={"phase": "phase10"},
                )
            )
        await session.commit()


async def _seed_feedback() -> uuid.UUID:
    async with async_session_factory() as session:
        version = (await session.scalars(select(DetectionVersion).limit(1))).first()
        assert version is not None
        now = datetime.now(UTC)
        alert = Alert(
            rule_id=version.rule_id,
            detection_version_id=version.id,
            dedupe_key=f"phase10-alert-{uuid.uuid4()}",
            severity="high",
            status="false_positive",
            title="Phase 10 feedback alert",
            description="Synthetic alert used for review verification",
            identity_name="phase10-user",
            occurred_at=now - timedelta(minutes=5),
            detected_at=now - timedelta(minutes=4),
            mitre_techniques=[],
            detail={},
        )
        session.add(alert)
        await session.flush()
        feedback = AlertFeedback(
            alert_id=alert.id,
            label="false_positive",
            reason="Expected administrative activity",
        )
        session.add(feedback)
        await session.commit()
        return feedback.id


async def _audit_actions() -> list[str]:
    async with async_session_factory() as session:
        result = await session.execute(select(AuditLog.action).order_by(AuditLog.created_at))
        return list(result.scalars().all())


async def test_coverage_categories_are_derived_and_missing_telemetry_is_not_clean(
    client: AsyncClient, super_admin: OperatorAccount
) -> None:
    await _seed_health()
    headers = await _headers(client, super_admin)

    response = await client.get("/api/v1/coverage", headers=headers)

    assert response.status_code == 200
    body = response.json()
    assert set(body["categories"]) == {"covered", "partial", "untested", "missing_telemetry"}
    assert body["method_version"] == "phase10-coverage-v1"
    initial_covered = body["categories"]["covered"]
    assert initial_covered > 0
    assert body["categories"]["missing_telemetry"] == 0
    assert all(
        item["reason_code"] == "covered"
        for item in body["coverage_rules"]
        if item["category"] == "covered"
    )

    async with async_session_factory() as session:
        source = await session.scalar(
            select(EventSource).where(EventSource.source_type == "windows_event_log")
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
    body = degraded.json()
    assert body["categories"]["missing_telemetry"] > 0
    assert body["categories"]["covered"] < initial_covered
    assert all(
        item["reason_code"] != "covered"
        for item in body["coverage_rules"]
        if item["category"] != "covered"
    )


async def test_workbench_joins_are_deterministic(
    client: AsyncClient, super_admin: OperatorAccount
) -> None:
    await _seed_health()
    feedback_id = await _seed_feedback()
    headers = await _headers(client, super_admin)

    first = await client.get("/api/v1/detection-workbench", headers=headers)
    second = await client.get("/api/v1/detection-workbench", headers=headers)

    assert first.status_code == 200
    assert second.status_code == 200
    assert first.json() == second.json()
    body = first.json()
    assert set(body["coverage_categories"]) == {
        "covered",
        "partial",
        "untested",
        "missing_telemetry",
    }
    assert any(item["source_type"] == "wazuh" for item in body["telemetry_gaps"])
    assert any(item["feedback_id"] == str(feedback_id) for item in body["feedback_reviews"])


async def test_feedback_review_does_not_mutate_rule_and_denials_are_audited(
    client: AsyncClient, super_admin: OperatorAccount, soc_analyst: OperatorAccount
) -> None:
    feedback_id = await _seed_feedback()
    headers = await _headers(client, super_admin)
    analyst_headers = await _headers(client, soc_analyst)

    before = await client.get("/api/v1/detection-workbench", headers=headers)
    assert before.status_code == 200
    review_item = next(
        item
        for item in before.json()["feedback_reviews"]
        if item["feedback_id"] == str(feedback_id)
    )

    denial = await client.post(
        f"/api/v1/detection-feedback/{feedback_id}/review",
        headers=analyst_headers,
        json={"decision": "rule_change_proposed", "reason": "Review thresholds"},
    )
    assert denial.status_code == 403
    assert "workbench.review_write_denied" in await _audit_actions()

    response = await client.post(
        f"/api/v1/detection-feedback/{feedback_id}/review",
        headers=headers,
        json={"decision": "rule_change_proposed", "reason": "Review thresholds"},
    )
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "rule_change_proposed"
    assert body["rule_key"] == review_item["rule_key"]

    async with async_session_factory() as session:
        review = await session.scalar(
            select(DetectionFeedbackReview).where(
                DetectionFeedbackReview.feedback_id == feedback_id
            )
        )
        assert review is not None
        assert review.status == "rule_change_proposed"
        version = await session.get(DetectionVersion, uuid.UUID(review_item["version_id"]))
        assert version is not None
        assert version.enabled is True
        rule = await session.get(DetectionRule, version.rule_id)
        assert rule is not None
        assert rule.status == "active"
