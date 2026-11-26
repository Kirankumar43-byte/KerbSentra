from __future__ import annotations

import json
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any
from uuid import UUID

import pytest
from httpx import AsyncClient

from app.core.config import get_settings
from app.core.time import utc_now

settings = get_settings()
FIXTURES = Path(__file__).parent / "fixtures"


async def _headers(client: AsyncClient, email: str, password: str) -> dict[str, str]:
    response = await client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": password},
    )
    assert response.status_code == 200, response.text
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


async def _admin_headers(client: AsyncClient, account: Any) -> dict[str, str]:
    return await _headers(client, account.email, account.password)


async def _ingest_logon(client: AsyncClient, source_name: str, ip_address: str) -> None:
    value = json.loads((FIXTURES / "windows_security_4624.json").read_text(encoding="utf-8"))
    value["event_id"] = f"{source_name}-event"
    value["recorded_at"] = utc_now().isoformat()
    value["payload"]["event_data"]["IpAddress"] = ip_address
    response = await client.post(
        "/api/v1/ingestion/events",
        headers={
            "X-Collector-Token": settings.ingestion_shared_secret.get_secret_value(),
            "Idempotency-Key": f"{source_name}-batch",
        },
        json={
            "source_name": source_name,
            "source_type": "windows_event_log",
            "data_class": "synthetic_fixture",
            "events": [value],
        },
    )
    assert response.status_code == 201, response.text


async def _rule_id(client: AsyncClient, headers: dict[str, str], key: str) -> str:
    response = await client.get("/api/v1/rules", headers=headers)
    assert response.status_code == 200
    matches = [item for item in response.json()["items"] if item["key"] == key]
    assert matches
    return str(matches[0]["id"])


def _native_definition() -> dict[str, Any]:
    return {
        "schema_version": 1,
        "required_sources": ["security"],
        "required_fields": ["action", "identity_name"],
        "selection": {
            "all": [
                {"field": "action", "op": "eq", "value": "logon_failed"},
                {"field": "identity_name", "op": "present"},
            ]
        },
        "correlation": {"fields": ["identity_name"]},
        "window_seconds": 300,
        "threshold": {
            "count": 3,
            "distinct_field": None,
            "distinct_min": None,
        },
        "dedupe_bucket_seconds": 300,
        "suppression_seconds": 900,
        "evidence_fields": [
            "id",
            "occurred_at",
            "provider",
            "event_code",
            "action",
            "outcome",
            "identity_name",
            "target_identity_name",
            "asset_name",
            "source_ip",
            "attributes",
        ],
    }


_SIGMA_RULE = """title: Sigma failed logon rule
id: sigma-failed-logon
description: Detects failed logon events for validation
status: test
level: high
author: Test Author
references:
  - https://example.invalid/rules/sigma-failed-logon
tags:
  - attack.t1110
  - sigma
logsource:
  product: windows
  service: security
detection:
  selection:
    EventID: 4625
    TargetUserName: lab-user
  condition: selection
falsepositives:
  - Known test activity
"""


@pytest.mark.asyncio
async def test_new_detection_routes_require_authentication(client: AsyncClient) -> None:
    for path in ("/api/v1/rules", "/api/v1/alerts", "/api/v1/coverage"):
        response = await client.get(path)
        assert response.status_code == 401, path
        assert response.json()["error"]["code"] == "auth.token_invalid"


@pytest.mark.asyncio
async def test_viewer_can_read_detections_but_cannot_manage_or_replay(
    client: AsyncClient, soc_viewer: Any
) -> None:
    headers = await _admin_headers(client, soc_viewer)
    rules = await client.get("/api/v1/rules", headers=headers)
    alerts = await client.get("/api/v1/alerts", headers=headers)
    coverage = await client.get("/api/v1/coverage", headers=headers)
    assert rules.status_code == alerts.status_code == coverage.status_code == 200
    assert len(rules.json()["items"]) == 12
    assert coverage.json()["rules"] == 12

    created = await client.post(
        "/api/v1/rules",
        headers=headers,
        json={
            "key": "KS-BLOCKED-001",
            "title": "Blocked rule",
            "description": "Viewer should not be able to create rules.",
            "severity": "low",
            "rationale": "Permission boundary verification.",
            "false_positive_notes": "None expected.",
            "definition": _native_definition(),
            "mitre_techniques": [{"id": "T1110", "name": "Brute Force"}],
        },
    )
    assert created.status_code == 403


@pytest.mark.asyncio
async def test_admin_can_validate_create_version_and_import_sigma(
    client: AsyncClient, super_admin: Any
) -> None:
    headers = await _admin_headers(client, super_admin)
    validation = await client.post(
        "/api/v1/rules/validate",
        headers=headers,
        json={
            "definition": _native_definition(),
            "mitre_techniques": [{"id": "T1110", "name": "Brute Force"}],
        },
    )
    assert validation.status_code == 200
    assert validation.json() == {"valid": True, "errors": []}

    created = await client.post(
        "/api/v1/rules",
        headers=headers,
        json={
            "key": "KS-CUSTOM-001",
            "title": "Custom failed logon rule",
            "description": "Custom native rule created through the API.",
            "severity": "medium",
            "rationale": "Custom rules use the same deterministic evaluator.",
            "false_positive_notes": "Review known administrative failures.",
            "definition": _native_definition(),
            "mitre_techniques": [{"id": "T1110", "name": "Brute Force"}],
        },
    )
    assert created.status_code == 201, created.text
    rule_id = created.json()["id"]
    assert created.json()["status"] == "draft"

    version = await client.post(
        f"/api/v1/rules/{rule_id}/versions",
        headers=headers,
        json={
            "version": "1.1.0",
            "severity": "high",
            "rationale": "Enabled version for validation.",
            "false_positive_notes": "Review before production use.",
            "definition": _native_definition(),
            "mitre_techniques": [{"id": "T1110", "name": "Brute Force"}],
            "enabled": True,
        },
    )
    assert version.status_code == 201, version.text
    assert version.json()["status"] == "active"

    disabled = await client.patch(
        f"/api/v1/rules/{rule_id}",
        headers=headers,
        json={"status": "disabled"},
    )
    assert disabled.status_code == 200
    assert disabled.json()["status"] == "disabled"

    imported = await client.post(
        "/api/v1/rules/import-sigma",
        headers=headers,
        json={"key": "KS-SIGMA-001", "sigma_source": _SIGMA_RULE},
    )
    assert imported.status_code == 201, imported.text
    assert imported.json()["versions"][0]["source_type"] == "sigma"
    assert imported.json()["versions"][0]["sigma_sha256"]

    rejected = await client.post(
        "/api/v1/rules/import-sigma",
        headers=headers,
        json={
            "key": "KS-SIGMA-BAD",
            "sigma_source": "title: Bad\nid: bad\nlogsource:\n  product: linux\n",
        },
    )
    assert rejected.status_code == 422
    assert rejected.json()["error"]["code"] == "detection.sigma_invalid"


@pytest.mark.asyncio
async def test_replay_creates_deduplicated_alerts_and_feedback_flow(
    client: AsyncClient, super_admin: Any, soc_analyst: Any, soc_viewer: Any
) -> None:
    admin_headers = await _admin_headers(client, super_admin)
    for index, ip_address in enumerate(("192.0.2.21", "192.0.2.22", "192.0.2.23"), start=1):
        await _ingest_logon(client, f"detection-api-{index}", ip_address)

    rule_id = await _rule_id(client, admin_headers, "KS-WIN-010")
    now = datetime.now(UTC)
    replay_payload = {
        "start": (now - timedelta(hours=1)).isoformat(),
        "end": (now + timedelta(minutes=5)).isoformat(),
    }
    replay = await client.post(
        f"/api/v1/rules/{rule_id}/replay",
        headers=admin_headers,
        json=replay_payload,
    )
    assert replay.status_code == 200, replay.text
    body = replay.json()
    assert body["events_evaluated"] == 3
    assert body["alerts_created"] >= 1

    alerts = await client.get("/api/v1/alerts", headers=admin_headers)
    assert alerts.status_code == 200
    alert = next(item for item in alerts.json()["items"] if item["rule_key"] == "KS-WIN-010")
    alert_id = str(alert["id"])
    assert len(alert["evidence"]) == 3
    assert alert["detail"]["correlation_values"]["identity_name"] == "LAB\\Administrator"

    duplicate = await client.post(
        f"/api/v1/rules/{rule_id}/replay",
        headers=admin_headers,
        json=replay_payload,
    )
    assert duplicate.status_code == 200
    assert duplicate.json()["alerts_created"] == 0
    assert duplicate.json()["alerts_suppressed"] >= 1

    analyst_headers = await _admin_headers(client, soc_analyst)
    updated = await client.patch(
        f"/api/v1/alerts/{alert_id}",
        headers=analyst_headers,
        json={"status": "investigating", "assigned_to": "analyst@example.com"},
    )
    assert updated.status_code == 200, updated.text
    assert updated.json()["status"] == "investigating"
    assert updated.json()["assigned_to"] == "analyst@example.com"

    feedback = await client.post(
        f"/api/v1/alerts/{alert_id}/feedback",
        headers=analyst_headers,
        json={"label": "true_positive", "reason": "Synthetic validation."},
    )
    assert feedback.status_code == 200
    assert feedback.json()["feedback"][0]["label"] == "true_positive"

    note = await client.post(
        f"/api/v1/alerts/{alert_id}/notes",
        headers=analyst_headers,
        json={"note": "Reviewed synthetic evidence."},
    )
    assert note.status_code == 200
    assert note.json()["notes"][0]["note"] == "Reviewed synthetic evidence."

    viewer_headers = await _admin_headers(client, soc_viewer)
    forbidden = await client.patch(
        f"/api/v1/alerts/{alert_id}",
        headers=viewer_headers,
        json={"status": "resolved"},
    )
    assert forbidden.status_code == 403

    forbidden_replay = await client.post(
        f"/api/v1/rules/{rule_id}/replay",
        headers=viewer_headers,
        json=replay_payload,
    )
    assert forbidden_replay.status_code == 403


@pytest.mark.asyncio
async def test_seeded_rule_tests_all_pass(client: AsyncClient, super_admin: Any) -> None:
    headers = await _admin_headers(client, super_admin)
    response = await client.get("/api/v1/rules", headers=headers)
    assert response.status_code == 200
    for rule in response.json()["items"]:
        run = await client.post(f"/api/v1/rules/{rule['id']}/tests/run", headers=headers)
        assert run.status_code == 200, run.text
        results = run.json()["results"]
        assert results, rule["key"]
        assert all(item["passed"] for item in results), (rule["key"], results)


@pytest.mark.asyncio
async def test_rule_identifiers_are_validated(client: AsyncClient, super_admin: Any) -> None:
    headers = await _admin_headers(client, super_admin)
    missing = await client.get(f"/api/v1/rules/{UUID(int=0)}", headers=headers)
    assert missing.status_code == 404
    assert missing.json()["error"]["code"] == "rule_not_found"
