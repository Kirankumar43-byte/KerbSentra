from __future__ import annotations

import base64
import hashlib
import json
import uuid
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import pytest
from httpx import AsyncClient
from sqlalchemy import select

from app.core.db import async_session_factory
from app.models import (
    Alert,
    AlertEvidence,
    AuditLog,
    DetectionVersion,
    EventSource,
    Identity,
    InvestigationRun,
    NormalizedEvent,
    RawEvent,
)
from app.services import ai_investigation as ai_service
from app.services import evidence as evidence_service
from app.services import response_simulation as response_service
from app.services.normalization import canonical_json_bytes
from tests.conftest import OperatorAccount, bearer_headers, login

LIVE_PLAYBOOK_ID = "71000000-0000-4000-8000-000000000005"


class StubProvider:
    async def generate(self, request: Any) -> str:
        return json.dumps(
            {
                "summary": "Stored event data was reviewed for this incident.",
                "severity_rationale": "The stored event has a failure outcome.",
                "evidence": [{"type": "event", "id": request.payload["evidence_catalog"][0]["id"]}],
                "mitre_mapping": [
                    {
                        "technique_id": "T1110",
                        "rationale": "Failure outcome aligns with brute force.",
                    }
                ],
                "confidence": 0.7,
                "confidence_basis": "Based only on supplied stored records.",
                "missing_evidence": ["No live directory state was supplied."],
                "investigation_steps": ["Review the cited stored event."],
                "recommended_actions": [
                    {
                        "type": "review_identity",
                        "rationale": "Analyst review can validate stored evidence.",
                        "evidence_refs": [request.payload["evidence_catalog"][0]["id"]],
                    }
                ],
                "limitations": ["Model-generated explanation; not deterministic evidence."],
            }
        )


async def _headers(client: AsyncClient, account: OperatorAccount) -> dict[str, str]:
    payload = await login(client, account.email, account.password)
    return await bearer_headers(str(payload["access_token"]))


async def _audit_actions() -> list[str]:
    async with async_session_factory() as session:
        result = await session.execute(select(AuditLog.action).order_by(AuditLog.created_at))
        return list(result.scalars().all())


async def _seed_alert_event() -> tuple[uuid.UUID, uuid.UUID, uuid.UUID]:
    async with async_session_factory() as session:
        source = EventSource(
            name="phase9-security",
            source_type="windows_event_log",
            data_class="synthetic_fixture",
        )
        session.add(source)
        await session.flush()
        identity = Identity(
            source="active_directory",
            normalized_name="phase9-user",
            display_name="Phase Nine User",
            kind="user",
            data_class="synthetic_fixture",
            directory_synced=False,
        )
        session.add(identity)
        await session.flush()
        event_id = uuid.uuid4()
        payload = {"event_id": str(event_id), "source": "phase9"}
        raw = RawEvent(
            event_source_id=source.id,
            payload=payload,
            payload_sha256=hashlib.sha256(canonical_json_bytes(payload)).hexdigest(),
            idempotency_key=f"phase9-{event_id}",
            data_class="synthetic_fixture",
            parse_status="accepted",
        )
        session.add(raw)
        await session.flush()
        now = datetime.now(UTC)
        session.add(
            NormalizedEvent(
                id=event_id,
                raw_event_id=raw.id,
                event_source_id=source.id,
                occurred_at=now - timedelta(minutes=5),
                provider="security",
                event_code="4625",
                action="logon_failure",
                outcome="failure",
                identity_id=identity.id,
                identity_name=identity.display_name,
                source_ip="192.0.2.50",
                attributes={},
                data_class="synthetic_fixture",
            )
        )
        version = (await session.scalars(select(DetectionVersion).limit(1))).first()
        assert version is not None
        alert = Alert(
            rule_id=version.rule_id,
            detection_version_id=version.id,
            dedupe_key=f"phase9-alert-{uuid.uuid4()}",
            group_key="phase9-user",
            severity="high",
            status="new",
            title="Phase 9 failed logon alert",
            description="Synthetic alert used for Phase 9 verification",
            identity_id=identity.id,
            identity_name=identity.display_name,
            source_ip="192.0.2.50",
            occurred_at=now - timedelta(minutes=5),
            detected_at=now - timedelta(minutes=4),
            mitre_techniques=[],
            detail={},
        )
        session.add(alert)
        await session.flush()
        session.add(
            AlertEvidence(
                alert_id=alert.id,
                normalized_event_id=event_id,
                role="primary",
                summary={"event_code": "4625"},
            )
        )
        await session.commit()
        return alert.id, event_id, identity.id


async def _create_incident(
    client: AsyncClient, headers: dict[str, str], alert_id: uuid.UUID
) -> str:
    response = await client.post(
        "/api/v1/incidents",
        headers=headers,
        json={"title": "Phase 9 case", "severity": "high", "alert_id": str(alert_id)},
    )
    assert response.status_code == 201, response.text
    return response.json()["id"]


async def _playbook_id(client: AsyncClient, headers: dict[str, str], key: str) -> str:
    response = await client.get("/api/v1/playbooks", headers=headers)
    assert response.status_code == 200, response.text
    for item in response.json()["items"]:
        if item["key"] == key:
            return item["id"]
    raise AssertionError(f"playbook not found: {key}")


async def test_incident_workflow_is_audited_and_validates_transitions(
    client: AsyncClient, super_admin: OperatorAccount
) -> None:
    headers = await _headers(client, super_admin)
    alert_id, event_id, _identity_id = await _seed_alert_event()
    incident_id = await _create_incident(client, headers, alert_id)

    detail = await client.get(f"/api/v1/incidents/{incident_id}", headers=headers)
    assert detail.status_code == 200
    assert detail.json()["alert_ids"] == [str(alert_id)]
    assert detail.json()["status"] == "new"

    note = await client.post(
        f"/api/v1/incidents/{incident_id}/notes",
        headers=headers,
        json={"body": "Reviewed the stored alert."},
    )
    assert note.status_code == 201, note.text

    link = await client.post(
        f"/api/v1/incidents/{incident_id}/events",
        headers=headers,
        json={"relation": "analyst_added", "normalized_event_id": str(event_id)},
    )
    assert link.status_code == 201, link.text
    assert link.json()["relation"] == "analyst_added"

    duplicate = await client.post(
        f"/api/v1/incidents/{incident_id}/events",
        headers=headers,
        json={"relation": "context", "normalized_event_id": str(event_id)},
    )
    assert duplicate.status_code == 409
    assert duplicate.json()["error"]["code"] == "incident.event_already_linked"

    duplicate_alert = await client.post(
        f"/api/v1/incidents/{incident_id}/events",
        headers=headers,
        json={"relation": "analyst_added", "alert_id": str(alert_id)},
    )
    assert duplicate_alert.status_code == 409

    invalid = await client.post(
        f"/api/v1/incidents/{incident_id}/transitions",
        headers=headers,
        json={"status": "contained_simulated"},
    )
    assert invalid.status_code == 409
    assert invalid.json()["error"]["code"] == "incident.invalid_transition"

    for status in ("investigating", "contained_simulated", "closed"):
        transition = await client.post(
            f"/api/v1/incidents/{incident_id}/transitions",
            headers=headers,
            json={"status": status, "summary": f"Moved to {status}."},
        )
        assert transition.status_code == 200, transition.text
    detail = await client.get(f"/api/v1/incidents/{incident_id}", headers=headers)
    assert detail.json()["status"] == "closed"
    assert detail.json()["closed_at"]

    timeline = await client.get(f"/api/v1/incidents/{incident_id}/timeline", headers=headers)
    assert timeline.status_code == 200
    kinds = {item["kind"] for item in timeline.json()["items"]}
    assert {"incident", "event", "note", "transition"}.issubset(kinds)

    report = await client.get(f"/api/v1/incidents/{incident_id}/report", headers=headers)
    assert report.status_code == 200
    assert report.json()["incident"]["id"] == incident_id
    assert report.json()["timeline"]["items"]

    actions = await _audit_actions()
    assert "incident.created" in actions
    assert actions.count("incident.transitioned") == 3


async def test_incident_permissions_are_enforced_and_denials_are_audited(
    client: AsyncClient, super_admin: OperatorAccount, soc_viewer: OperatorAccount
) -> None:
    admin_headers = await _headers(client, super_admin)
    viewer_headers = await _headers(client, soc_viewer)
    alert_id, _event_id, _identity_id = await _seed_alert_event()

    denied = await client.post(
        "/api/v1/incidents",
        headers=viewer_headers,
        json={"title": "Viewer case", "severity": "low", "alert_id": str(alert_id)},
    )
    assert denied.status_code == 403
    assert denied.json()["error"]["code"] == "authz.function_denied"

    denied_read = await client.get("/api/v1/incidents", headers=viewer_headers)
    assert denied_read.status_code == 200

    incident_id = await _create_incident(client, admin_headers, alert_id)
    denied_detail = await client.get(f"/api/v1/incidents/{incident_id}", headers=viewer_headers)
    assert denied_detail.status_code == 200
    assert "incident.write_denied" in await _audit_actions()


async def test_event_evidence_hash_and_tamper_detection_are_recorded(
    client: AsyncClient, super_admin: OperatorAccount
) -> None:
    headers = await _headers(client, super_admin)
    alert_id, event_id, _identity_id = await _seed_alert_event()
    incident_id = await _create_incident(client, headers, alert_id)

    collected = await client.post(
        f"/api/v1/incidents/{incident_id}/evidence/event",
        headers=headers,
        params={"normalized_event_id": str(event_id)},
    )
    assert collected.status_code == 201, collected.text
    evidence_id = collected.json()["id"]
    assert collected.json()["source_type"] == "event"
    assert len(collected.json()["sha256"]) == 64

    verified = await client.post(f"/api/v1/evidence/{evidence_id}/verify", headers=headers)
    assert verified.status_code == 200, verified.text
    assert verified.json()["matched"] is True

    custody = await client.get(f"/api/v1/evidence/{evidence_id}/custody", headers=headers)
    assert custody.status_code == 200
    assert {item["action"] for item in custody.json()["items"]} >= {"collected", "verified"}

    download = await client.get(f"/api/v1/evidence/{evidence_id}/download", headers=headers)
    assert download.status_code == 200
    assert download.json()["sha256"] == collected.json()["sha256"]


async def test_upload_validation_storage_and_tamper_detection(
    client: AsyncClient, super_admin: OperatorAccount
) -> None:
    headers = await _headers(client, super_admin)
    alert_id, _event_id, _identity_id = await _seed_alert_event()
    incident_id = await _create_incident(client, headers, alert_id)
    content = b"synthetic evidence payload\n"

    uploaded = await client.post(
        f"/api/v1/incidents/{incident_id}/evidence",
        headers=headers,
        json={
            "content_base64": base64.b64encode(content).decode("ascii"),
            "filename": "capture.log",
            "mime_type": "text/plain",
            "data_class": "synthetic_fixture",
        },
    )
    assert uploaded.status_code == 201, uploaded.text
    evidence_id = uploaded.json()["id"]
    expected = hashlib.sha256(content).hexdigest()
    assert uploaded.json()["sha256"] == expected
    assert uploaded.json()["source_type"] == "upload"

    verified = await client.post(f"/api/v1/evidence/{evidence_id}/verify", headers=headers)
    assert verified.status_code == 200
    assert verified.json()["matched"] is True

    path: Path = evidence_service.settings.evidence_storage_path / uploaded.json()["id"]
    path = path.with_suffix(".log")
    assert path.is_file()
    path.write_bytes(b"tampered\n")
    tampered = await client.post(f"/api/v1/evidence/{evidence_id}/verify", headers=headers)
    assert tampered.status_code == 200
    assert tampered.json()["matched"] is False

    raw_upload = await client.post(
        f"/api/v1/incidents/{incident_id}/evidence",
        headers={**headers, "Content-Type": "application/octet-stream"},
        params={
            "filename": "raw.txt",
            "mime_type": "text/plain",
            "data_class": "synthetic_fixture",
        },
        content=b"raw evidence",
    )
    assert raw_upload.status_code == 201, raw_upload.text
    assert raw_upload.json()["original_filename"] == "raw.txt"

    bad_type = await client.post(
        f"/api/v1/incidents/{incident_id}/evidence",
        headers=headers,
        json={
            "content_base64": base64.b64encode(b"x").decode("ascii"),
            "filename": "payload.exe",
            "mime_type": "text/plain",
            "data_class": "synthetic_fixture",
        },
    )
    assert bad_type.status_code == 400
    assert bad_type.json()["error"]["code"] == "evidence.invalid_file_type"

    traversal = await client.post(
        f"/api/v1/incidents/{incident_id}/evidence",
        headers=headers,
        json={
            "content_base64": base64.b64encode(b"x").decode("ascii"),
            "filename": "../payload.txt",
            "mime_type": "text/plain",
            "data_class": "synthetic_fixture",
        },
    )
    assert traversal.status_code == 422

    assert "evidence.verified" in await _audit_actions()


async def test_response_flow_is_simulation_only_and_blocks_self_approval_and_replay(
    client: AsyncClient,
    super_admin: OperatorAccount,
    soc_admin: OperatorAccount,
    soc_analyst: OperatorAccount,
) -> None:
    requester_headers = await _headers(client, soc_analyst)
    approver_headers = await _headers(client, soc_admin)
    executor_headers = await _headers(client, super_admin)
    alert_id, _event_id, _identity_id = await _seed_alert_event()
    incident_id = await _create_incident(client, requester_headers, alert_id)
    playbook_id = await _playbook_id(client, requester_headers, "disable-account-simulation")

    request_response = await client.post(
        "/api/v1/response/requests",
        headers=requester_headers,
        json={
            "incident_id": incident_id,
            "playbook_id": playbook_id,
            "target_type": "identity",
            "target_identifier": "phase9-user",
            "environment_name": "local-simulation",
            "reason": "Synthetic failed logon investigation",
        },
    )
    assert request_response.status_code == 201, request_response.text
    approval_id = request_response.json()["id"]
    assert request_response.json()["status"] == "pending"
    assert request_response.json()["limitations"]

    self_approve = await client.post(
        f"/api/v1/response/requests/{approval_id}/decision",
        headers=requester_headers,
        json={"decision": "approve"},
    )
    assert self_approve.status_code == 403
    assert self_approve.json()["error"]["code"] == "authz.function_denied"

    wrong_target = await client.post(
        "/api/v1/response/requests",
        headers=requester_headers,
        json={
            "incident_id": incident_id,
            "playbook_id": playbook_id,
            "target_type": "ip_address",
            "target_identifier": "192.0.2.50",
            "environment_name": "local-simulation",
            "reason": "Mismatched target for account action",
        },
    )
    assert wrong_target.status_code == 400
    assert wrong_target.json()["error"]["code"] == "response.target_type_mismatch"

    live_playbook = await client.post(
        "/api/v1/response/requests",
        headers=requester_headers,
        json={
            "incident_id": incident_id,
            "playbook_id": LIVE_PLAYBOOK_ID,
            "target_type": "identity",
            "target_identifier": "phase9-user",
            "environment_name": "local-simulation",
            "reason": "Live playbook must be rejected",
        },
    )
    assert live_playbook.status_code == 409
    assert live_playbook.json()["error"]["code"] == "response.playbook_unavailable"

    approved = await client.post(
        f"/api/v1/response/requests/{approval_id}/decision",
        headers=approver_headers,
        json={"decision": "approve", "note": "Approved for local simulation"},
    )
    assert approved.status_code == 200, approved.text
    assert approved.json()["status"] == "approved"
    assert approved.json()["approved_by"]

    replay_decision = await client.post(
        f"/api/v1/response/requests/{approval_id}/decision",
        headers=approver_headers,
        json={"decision": "approve"},
    )
    assert replay_decision.status_code == 409
    assert replay_decision.json()["error"]["code"] == "response.not_pending"

    executed = await client.post(
        f"/api/v1/response/requests/{approval_id}/execute",
        headers=executor_headers,
    )
    assert executed.status_code == 201, executed.text
    execution_id = executed.json()["id"]
    assert executed.json()["mode"] == "simulation"
    assert executed.json()["status"] == "succeeded"
    assert executed.json()["result"]["changed_external_state"] is False

    replay = await client.post(
        f"/api/v1/response/requests/{approval_id}/execute",
        headers=executor_headers,
    )
    assert replay.status_code == 409
    assert replay.json()["error"]["code"] == "response.already_executed"

    detail = await client.get(
        f"/api/v1/response/executions/{execution_id}", headers=executor_headers
    )
    assert detail.status_code == 200
    assert detail.json()["id"] == execution_id

    actions = await _audit_actions()
    assert "response.requested" in actions
    assert "response.approved" in actions
    assert "response.executed_simulation" in actions
    assert "response.replay_rejected" in actions


async def test_response_approval_expiry_is_enforced(
    client: AsyncClient,
    monkeypatch: pytest.MonkeyPatch,
    soc_admin: OperatorAccount,
    soc_analyst: OperatorAccount,
) -> None:
    monkeypatch.setattr(response_service.settings, "response_approval_ttl_seconds", -1)
    requester_headers = await _headers(client, soc_analyst)
    approver_headers = await _headers(client, soc_admin)
    alert_id, _event_id, _identity_id = await _seed_alert_event()
    incident_id = await _create_incident(client, requester_headers, alert_id)
    playbook_id = await _playbook_id(client, requester_headers, "block-ip-simulation")

    created = await client.post(
        "/api/v1/response/requests",
        headers=requester_headers,
        json={
            "incident_id": incident_id,
            "playbook_id": playbook_id,
            "target_type": "ip_address",
            "target_identifier": "192.0.2.77",
            "environment_name": "local-simulation",
            "reason": "Expired approval verification",
        },
    )
    assert created.status_code == 201, created.text
    approval_id = created.json()["id"]

    decision = await client.post(
        f"/api/v1/response/requests/{approval_id}/decision",
        headers=approver_headers,
        json={"decision": "approve"},
    )
    assert decision.status_code == 409
    assert decision.json()["error"]["code"] == "response.expired"
    assert "response.expired" in await _audit_actions()


async def test_incident_ai_link_requires_ai_permission_and_stores_incident_id(
    client: AsyncClient,
    super_admin: OperatorAccount,
    soc_viewer: OperatorAccount,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    admin_headers = await _headers(client, super_admin)
    viewer_headers = await _headers(client, soc_viewer)
    alert_id, _event_id, identity_id = await _seed_alert_event()
    incident_id = await _create_incident(client, admin_headers, alert_id)

    monkeypatch.setattr(ai_service.settings, "ai_enabled", True)
    monkeypatch.setattr(ai_service, "get_provider", lambda _configuration: StubProvider())
    configurations = await client.get("/api/v1/model-configurations", headers=admin_headers)
    configuration_id = configurations.json()["items"][0]["id"]
    enabled = await client.put(
        f"/api/v1/model-configurations/{configuration_id}",
        headers=admin_headers,
        json={"enabled": True},
    )
    assert enabled.status_code == 200

    denied = await client.post(
        f"/api/v1/incidents/{incident_id}/investigations",
        headers=viewer_headers,
        json={"subject_type": "identity", "subject_id": str(identity_id)},
    )
    assert denied.status_code == 403

    invoked = await client.post(
        f"/api/v1/incidents/{incident_id}/investigations",
        headers=admin_headers,
        json={"subject_type": "identity", "subject_id": str(identity_id)},
    )
    assert invoked.status_code == 201, invoked.text
    assert invoked.json()["incident_id"] == incident_id

    listed = await client.get(
        f"/api/v1/incidents/{incident_id}/investigations", headers=admin_headers
    )
    assert listed.status_code == 200
    assert [item["incident_id"] for item in listed.json()["items"]] == [incident_id]

    async with async_session_factory() as session:
        run = (await session.scalars(select(InvestigationRun).limit(1))).first()
        assert run is not None
        assert str(run.incident_id) == incident_id
