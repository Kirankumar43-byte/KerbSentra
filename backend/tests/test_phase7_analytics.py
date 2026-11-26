from __future__ import annotations

import hashlib
import uuid
from datetime import UTC, datetime, timedelta
from typing import Any

import pytest
from httpx import AsyncClient
from sqlalchemy import select

from app.analytics.behavior import build_behavior
from app.analytics.config import AnalyticsConfig
from app.analytics.correlation import build_correlations
from app.analytics.privilege import analyze_privilege_exposure
from app.analytics.risk import calculate_risk
from app.analytics.timeline import build_timeline
from app.core.config import get_settings
from app.core.db import async_session_factory
from app.models import (
    Alert,
    AlertEvidence,
    Asset,
    DetectionVersion,
    EventSource,
    Identity,
    NormalizedEvent,
    RawEvent,
)
from tests.conftest import OperatorAccount, bearer_headers, login

settings = get_settings()


def _config() -> AnalyticsConfig:
    return AnalyticsConfig.from_settings(settings)


def _event(
    identifier: uuid.UUID,
    occurred_at: datetime,
    *,
    identity_id: uuid.UUID | None = None,
    identity_name: str | None = None,
    target_identity_id: uuid.UUID | None = None,
    target_identity_name: str | None = None,
    asset_id: uuid.UUID | None = None,
    asset_name: str | None = None,
    action: str = "logon",
    outcome: str = "success",
    event_code: str = "4624",
    source_ip: str | None = None,
    clock_skew_seconds: float | None = None,
) -> dict[str, Any]:
    return {
        "id": identifier,
        "occurred_at": occurred_at,
        "identity_id": identity_id,
        "identity_name": identity_name,
        "target_identity_id": target_identity_id,
        "target_identity_name": target_identity_name,
        "asset_id": asset_id,
        "asset_name": asset_name,
        "action": action,
        "outcome": outcome,
        "event_code": event_code,
        "provider": "security",
        "source_ip": source_ip,
        "attributes": {},
        "clock_skew_seconds": clock_skew_seconds,
        "mitre_technique": None,
        "data_class": "synthetic_fixture",
    }


def test_analytics_config_hash_is_stable_and_version_sensitive() -> None:
    config = _config()
    assert config.config_hash == _config().config_hash
    changed = AnalyticsConfig.from_settings(settings.model_copy(update={"risk_high_threshold": 70}))
    assert changed.config_hash != config.config_hash


def test_risk_calculation_is_deterministic_and_explains_evidence() -> None:
    config = _config()
    now = datetime(2026, 11, 25, 12, tzinfo=UTC)
    identity_id = uuid.uuid4()
    asset_one = uuid.uuid4()
    asset_two = uuid.uuid4()
    events = [
        _event(
            uuid.uuid4(),
            now - timedelta(minutes=30 - index),
            identity_id=identity_id,
            asset_id=asset_one,
            action="logon_failure",
            outcome="failure",
            event_code="4625",
        )
        for index in range(3)
    ]
    events.append(
        _event(
            uuid.uuid4(),
            now - timedelta(minutes=1),
            identity_id=identity_id,
            asset_id=asset_one,
            action="logon_success",
            outcome="success",
        )
    )
    events.append(
        _event(
            uuid.uuid4(),
            now - timedelta(minutes=2),
            identity_id=identity_id,
            asset_id=asset_two,
            action="process_creation",
            event_code="4688",
        )
    )
    alerts = [
        {
            "id": uuid.uuid4(),
            "occurred_at": now - timedelta(minutes=5),
            "severity": "high",
            "rule_key": "KS-RULE-001",
        }
    ]
    identity = {
        "id": identity_id,
        "kind": "privileged_user",
        "privilege_tier": "domain_admin",
        "display_name": "Fixture Admin",
        "normalized_name": "fixture.admin",
        "last_logon_at": now - timedelta(days=1),
        "data_class": "synthetic_fixture",
    }
    first = calculate_risk(identity, events, alerts, [], [], config, now)
    second = calculate_risk(identity, events, alerts, [], [], config, now)
    assert first == second
    assert first["score"] > 0
    assert first["score"] <= 100
    assert first["status"] == "observed"
    assert first["sufficiency"] in {"moderate", "strong"}
    assert {"auth_failures", "success_after_failures", "high_severity_alert"} <= {
        item["key"] for item in first["indicators"]
    }
    assert all(item["evidence"] for item in first["indicators"])


def test_risk_without_evidence_is_insufficient() -> None:
    config = _config()
    now = datetime(2026, 11, 25, 12, tzinfo=UTC)
    result = calculate_risk(
        {
            "id": uuid.uuid4(),
            "kind": "user",
            "privilege_tier": None,
            "display_name": "Quiet User",
            "normalized_name": "quiet.user",
            "last_logon_at": None,
            "data_class": "synthetic_fixture",
        },
        [],
        [],
        [],
        [],
        config,
        now,
    )
    assert result["score"] == 0
    assert result["category"] == "Low"
    assert result["status"] == "insufficient_telemetry"
    assert result["sufficiency"] == "insufficient"


def test_correlations_are_bounded_traceable_and_idempotent() -> None:
    config = _config()
    now = datetime(2026, 11, 25, 12, tzinfo=UTC)
    identity_id = uuid.uuid4()
    asset_id = uuid.uuid4()
    events = [
        _event(
            uuid.uuid4(),
            now - timedelta(minutes=20 - index),
            identity_id=identity_id,
            asset_id=asset_id,
            outcome="failure",
            event_code="4625",
            source_ip="10.0.0.8",
        )
        for index in range(3)
    ]
    events.append(
        _event(
            uuid.uuid4(),
            now - timedelta(minutes=1),
            identity_id=identity_id,
            asset_id=asset_id,
            outcome="success",
            event_code="4624",
            source_ip="10.0.0.8",
        )
    )
    events.append(
        _event(
            uuid.uuid4(),
            now - timedelta(seconds=30),
            identity_id=uuid.uuid4(),
            source_ip="10.0.0.8",
        )
    )
    first = build_correlations(events, [], [], config)
    second = build_correlations(events, [], [], config)
    assert {item["rule_id"] for item in first} >= {"KS-COR-001", "KS-COR-003", "KS-COR-006"}
    assert [item["dedupe_key"] for item in first] == [item["dedupe_key"] for item in second]
    assert all(item["evidence"] for item in first)
    assert all(item["basis"] in {"observed", "inferred"} for item in first)
    unrelated = [
        _event(
            uuid.uuid4(), now, identity_id=uuid.uuid4(), asset_id=uuid.uuid4(), source_ip="10.9.9.9"
        ),
        _event(
            uuid.uuid4(),
            now + timedelta(minutes=1),
            identity_id=uuid.uuid4(),
            asset_id=uuid.uuid4(),
            source_ip="10.8.8.8",
        ),
    ]
    assert build_correlations(unrelated, [], [], config) == []


def test_timeline_orders_events_and_preserves_timestamp_reliability() -> None:
    now = datetime(2026, 11, 25, 12, tzinfo=UTC)
    first_id = uuid.uuid4()
    second_id = uuid.uuid4()
    third_id = uuid.uuid4()
    events = [
        _event(first_id, now - timedelta(minutes=5), identity_name="alice", asset_name="ws-01"),
        _event(
            second_id,
            now - timedelta(minutes=1),
            identity_name="alice",
            asset_name="ws-01",
            clock_skew_seconds=180,
        ),
        _event(third_id, now - timedelta(minutes=10)),
    ]
    alerts = [
        {
            "id": uuid.uuid4(),
            "severity": "high",
            "rule_key": "KS-RULE-002",
            "evidence_event_ids": [second_id],
        }
    ]
    correlations = [
        {
            "id": uuid.uuid4(),
            "evidence": [{"type": "event", "id": str(second_id)}],
        }
    ]
    entries = build_timeline(events, alerts, correlations, display_timezone="UTC")
    assert [entry["event_id"] for entry in entries] == [
        str(third_id),
        str(first_id),
        str(second_id),
    ]
    by_id = {entry["event_id"]: entry for entry in entries}
    assert by_id[str(second_id)]["timestamp_reliability"] == "clock_skew"
    assert by_id[str(second_id)]["alert_ids"]
    assert by_id[str(second_id)]["correlation_ids"] == [str(correlations[0]["id"])]
    assert all(entry["source_event_id"] for entry in entries)
    assert build_timeline([{"id": None, "occurred_at": now}], [], []) == []


def test_behavior_baseline_detects_anomaly_only_with_sufficient_samples() -> None:
    config = _config()
    now = datetime(2026, 11, 25, 23, 59, 59, 999999, tzinfo=UTC)
    analysis_start = now.replace(hour=0, minute=0, second=0, microsecond=0) - timedelta(days=1)
    baseline_start = analysis_start - timedelta(days=config.baseline_period_days)
    events = [
        _event(uuid.uuid4(), baseline_start + timedelta(days=index, hours=1))
        for index in range(config.baseline_period_days)
    ]
    events.extend(
        _event(uuid.uuid4(), analysis_start + timedelta(hours=index + 1)) for index in range(6)
    )
    baseline, anomaly = build_behavior(str(uuid.uuid4()), events, config, now)
    assert baseline["sufficiency"] == "sufficient"
    assert baseline["sample_size"] == config.baseline_period_days
    assert anomaly is not None
    assert anomaly["result_type"] == "statistical"
    assert anomaly["observed"]["value"] == 6
    assert anomaly["evidence"]
    short_events = [
        _event(uuid.uuid4(), baseline_start + timedelta(days=index)) for index in range(2)
    ]
    short_baseline, short_anomaly = build_behavior(str(uuid.uuid4()), short_events, config, now)
    assert short_baseline["sufficiency"] == "insufficient"
    assert short_anomaly is None


def test_privilege_exposure_distinguishes_verified_from_unknown() -> None:
    config = _config()
    identity_id = uuid.uuid4()
    verified = analyze_privilege_exposure(
        {
            "id": identity_id,
            "privilege_tier": "domain_admin",
            "kind": "user",
            "data_class": "synthetic_fixture",
        },
        [],
        [],
        [],
        None,
        config,
    )
    unknown = analyze_privilege_exposure(
        {
            "id": uuid.uuid4(),
            "privilege_tier": None,
            "kind": "user",
            "data_class": "synthetic_fixture",
        },
        [],
        [],
        [],
        None,
        config,
    )
    assert verified["privilege_status"] == "verified"
    assert unknown["privilege_status"] == "unknown"
    assert verified["privilege_basis"]


async def _seed_phase7_data() -> tuple[uuid.UUID, uuid.UUID, list[uuid.UUID]]:
    async with async_session_factory() as session:
        source = EventSource(
            name="phase7-security", source_type="windows_event_log", data_class="synthetic_fixture"
        )
        session.add(source)
        await session.flush()
        identity = Identity(
            source="active_directory",
            normalized_name="alice",
            display_name="Alice",
            kind="privileged_user",
            privilege_tier="domain_admin",
            data_class="synthetic_fixture",
            directory_synced=True,
        )
        asset = Asset(
            source="active_directory",
            normalized_name="ws-01",
            hostname="WS-01",
            asset_type="workstation",
            data_class="synthetic_fixture",
            directory_synced=True,
        )
        session.add_all([identity, asset])
        await session.flush()
        now = datetime.now(UTC)
        config = _config()
        analysis_start = now.replace(hour=0, minute=0, second=0, microsecond=0) - timedelta(
            days=config.baseline_analysis_days
        )
        baseline_start = analysis_start - timedelta(days=config.baseline_period_days)
        event_ids: list[uuid.UUID] = []
        for index in range(config.baseline_period_days):
            event_id = uuid.uuid4()
            payload = {"event_id": str(event_id), "baseline_index": index}
            raw = RawEvent(
                event_source_id=source.id,
                payload=payload,
                payload_sha256=hashlib.sha256(str(payload).encode()).hexdigest(),
                idempotency_key=f"phase7-baseline-{index}",
                data_class="synthetic_fixture",
                parse_status="accepted",
            )
            session.add(raw)
            await session.flush()
            session.add(
                NormalizedEvent(
                    id=event_id,
                    raw_event_id=raw.id,
                    event_source_id=source.id,
                    occurred_at=baseline_start + timedelta(days=index, hours=1),
                    provider="security",
                    event_code="4624",
                    action="logon_success",
                    outcome="success",
                    identity_id=identity.id,
                    identity_name="alice",
                    asset_id=asset.id,
                    asset_name="WS-01",
                    source_ip="10.10.10.10",
                    attributes={},
                    data_class="synthetic_fixture",
                )
            )
        for index in range(5):
            event_id = uuid.uuid4()
            event_ids.append(event_id)
            payload = {"event_id": str(event_id), "index": index}
            raw = RawEvent(
                event_source_id=source.id,
                payload=payload,
                payload_sha256=hashlib.sha256(str(payload).encode()).hexdigest(),
                idempotency_key=f"phase7-{index}",
                data_class="synthetic_fixture",
                parse_status="accepted",
            )
            session.add(raw)
            await session.flush()
            session.add(
                NormalizedEvent(
                    id=event_id,
                    raw_event_id=raw.id,
                    event_source_id=source.id,
                    occurred_at=now - timedelta(minutes=20 - index * 3),
                    provider="security",
                    event_code="4625" if index < 3 else "4624",
                    action="logon_failure" if index < 3 else "logon_success",
                    outcome="failure" if index < 3 else "success",
                    identity_id=identity.id,
                    identity_name="alice",
                    asset_id=asset.id,
                    asset_name="WS-01",
                    source_ip="10.10.10.10",
                    attributes={},
                    data_class="synthetic_fixture",
                )
            )
        version = (await session.scalars(select(DetectionVersion).limit(1))).first()
        assert version is not None
        alert = Alert(
            rule_id=version.rule_id,
            detection_version_id=version.id,
            dedupe_key=f"phase7-alert-{uuid.uuid4()}",
            group_key="alice",
            severity="high",
            status="new",
            title="Fixture failed logon alert",
            description="Synthetic failed logon alert for Phase 7 verification",
            identity_id=identity.id,
            identity_name="alice",
            asset_id=asset.id,
            asset_name="WS-01",
            source_ip="10.10.10.10",
            occurred_at=now - timedelta(minutes=10),
            detected_at=now - timedelta(minutes=9),
            mitre_techniques=[],
            detail={},
        )
        session.add(alert)
        await session.flush()
        session.add(
            AlertEvidence(
                alert_id=alert.id,
                normalized_event_id=event_ids[0],
                role="primary",
                summary={"event_code": "4625"},
            )
        )
        await session.commit()
        return identity.id, asset.id, event_ids


async def _headers(client: AsyncClient, account: OperatorAccount) -> dict[str, str]:
    payload = await login(client, account.email, account.password)
    return await bearer_headers(str(payload["access_token"]))


async def test_phase7_api_recalculation_replay_and_read_routes(
    client: AsyncClient, super_admin: OperatorAccount
) -> None:
    identity_id, asset_id, _event_ids = await _seed_phase7_data()
    headers = await _headers(client, super_admin)

    recalculation = await client.post("/api/v1/analytics/risk/recalculate", headers=headers)
    assert recalculation.status_code == 200, recalculation.text
    first_result = recalculation.json()
    assert first_result["identities_processed"] >= 1
    assert first_result["records_created"] >= 1
    repeated = await client.post("/api/v1/analytics/risk/recalculate", headers=headers)
    assert repeated.status_code == 200
    assert repeated.json()["records_created"] == 0

    replay = await client.post("/api/v1/analytics/correlation/replay", headers=headers)
    assert replay.status_code == 200, replay.text
    assert replay.json()["records_created"] >= 1
    repeated_replay = await client.post("/api/v1/analytics/correlation/replay", headers=headers)
    assert repeated_replay.json()["records_created"] == 0

    overview = await client.get("/api/v1/analytics/identity-risk", headers=headers)
    assert overview.status_code == 200
    assert any(item["identity_id"] == str(identity_id) for item in overview.json()["items"])

    profile = await client.get(f"/api/v1/identities/{identity_id}/risk", headers=headers)
    assert profile.status_code == 200
    assert profile.json()["current_score"] > 0
    assert profile.json()["indicators"]

    investigation = await client.get(
        f"/api/v1/identities/{identity_id}/investigation", headers=headers
    )
    assert investigation.status_code == 200
    assert investigation.json()["identity_id"] == str(identity_id)
    assert investigation.json()["correlations"]

    asset = await client.get(f"/api/v1/assets/{asset_id}/investigation", headers=headers)
    assert asset.status_code == 200
    assert asset.json()["asset_id"] == str(asset_id)

    correlations = await client.get("/api/v1/correlations", headers=headers)
    assert correlations.status_code == 200
    assert correlations.json()["items"]

    graph = await client.get(
        f"/api/v1/correlations/graph?identity_id={identity_id}", headers=headers
    )
    assert graph.status_code == 200
    assert graph.json()["nodes"]
    assert graph.json()["edges"]
    assert all(edge["basis"] in {"observed", "inferred"} for edge in graph.json()["edges"])
    assert all("exploitable" not in edge for edge in graph.json()["edges"])

    timeline = await client.get(f"/api/v1/identities/{identity_id}/timeline", headers=headers)
    assert timeline.status_code == 200
    assert timeline.json()["items"]
    assert all(item["source_event_id"] for item in timeline.json()["items"])
    assert timeline.json()["reconstructed_sequence_not_proven_attack_chain"] is True

    global_timeline = await client.get("/api/v1/timeline?display_timezone=UTC", headers=headers)
    assert global_timeline.status_code == 200
    assert global_timeline.json()["items"]

    anomalies = await client.get("/api/v1/analytics/identity-anomalies", headers=headers)
    assert anomalies.status_code == 200
    assert anomalies.json()["items"]
    assert all(item["result_type"] == "statistical" for item in anomalies.json()["items"])

    exposure = await client.get(
        "/api/v1/analytics/privilege-exposure?verified_only=true", headers=headers
    )
    assert exposure.status_code == 200
    assert any(item["privilege_status"] == "verified" for item in exposure.json()["items"])

    audit = await client.get(
        "/api/v1/admin/audit?action=analytics.risk_recalculated", headers=headers
    )
    assert audit.status_code == 200
    assert audit.json()


async def test_phase7_rbac_and_validation(
    client: AsyncClient,
    soc_viewer: OperatorAccount,
    soc_analyst: OperatorAccount,
) -> None:
    identity_id, _asset_id, _event_ids = await _seed_phase7_data()
    viewer_headers = await _headers(client, soc_viewer)

    assert (await client.get("/api/v1/correlations", headers=viewer_headers)).status_code == 200
    assert (
        await client.get(f"/api/v1/identities/{identity_id}/risk", headers=viewer_headers)
    ).status_code == 200
    assert (await client.get("/api/v1/timeline", headers=viewer_headers)).status_code == 200
    forbidden = await client.post("/api/v1/analytics/risk/recalculate", headers=viewer_headers)
    assert forbidden.status_code == 403
    assert forbidden.json()["error"]["code"] == "authz.function_denied"
    replay_forbidden = await client.post(
        "/api/v1/analytics/correlation/replay", headers=viewer_headers
    )
    assert replay_forbidden.status_code == 403

    analyst_headers = await _headers(client, soc_analyst)
    assert (
        await client.get("/api/v1/correlations/graph", headers=analyst_headers)
    ).status_code == 200
    assert (
        await client.post("/api/v1/analytics/correlation/replay", headers=analyst_headers)
    ).status_code == 403

    missing = await client.get(f"/api/v1/identities/{uuid.uuid4()}/risk", headers=viewer_headers)
    assert missing.status_code == 404
    assert missing.json()["error"]["code"] == "identity_not_found"

    invalid_timezone = await client.get(
        "/api/v1/timeline?display_timezone=Not/AZone", headers=viewer_headers
    )
    assert invalid_timezone.status_code == 400
    assert invalid_timezone.json()["error"]["code"] == "analytics.invalid_timezone"

    invalid_cursor = await client.get(
        "/api/v1/analytics/identity-risk?cursor=not-a-number", headers=viewer_headers
    )
    assert invalid_cursor.status_code == 400
    assert invalid_cursor.json()["error"]["code"] == "analytics.invalid_cursor"


@pytest.mark.parametrize(
    "path",
    [
        "/api/v1/analytics/identity-risk",
        "/api/v1/correlations",
        "/api/v1/correlations/graph",
        "/api/v1/timeline",
        "/api/v1/analytics/identity-anomalies",
        "/api/v1/analytics/privilege-exposure",
    ],
)
async def test_phase7_read_routes_require_authentication(client: AsyncClient, path: str) -> None:
    response = await client.get(path)
    assert response.status_code == 401
    assert response.json()["error"]["code"] == "auth.token_invalid"
