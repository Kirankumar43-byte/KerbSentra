from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import Any

from httpx import AsyncClient
from sqlalchemy import func, select

from app.core.db import async_session_factory
from app.models import Asset, Identity, NormalizedEvent
from tests.conftest import OperatorAccount, bearer_headers, login

_COLLECTOR_HEADERS = {"X-Collector-Token": "test-collector-secret-not-for-deployment"}


async def _headers(client: AsyncClient, account: OperatorAccount) -> dict[str, str]:
    payload = await login(client, account.email, account.password)
    return await bearer_headers(str(payload["access_token"]))


def _lab_live_batch(event_id: str) -> dict[str, Any]:
    return {
        "source_name": "fixture-wazuh-lab",
        "source_type": "wazuh",
        "data_class": "lab_live",
        "events": [
            {
                "event_id": event_id,
                "idempotency_key": event_id,
                "recorded_at": datetime.now(UTC).isoformat(),
                "payload": {
                    "rule": {"id": "9001", "level": 5, "description": "lab live test"},
                    "agent": {"id": "001", "name": "LAB-WIN-01"},
                    "location": "eventlog",
                    "data": {"srcip": "10.20.30.41", "dstuser": "lab\\alice"},
                },
            }
        ],
    }


async def test_integration_status_is_api_backed_and_permissions_are_enforced(
    client: AsyncClient, super_admin: OperatorAccount, soc_viewer: OperatorAccount
) -> None:
    headers = await _headers(client, super_admin)
    response = await client.get("/api/v1/integrations/status", headers=headers)
    assert response.status_code == 200
    body = response.json()
    assert {item["name"] for item in body["items"]} == {"wazuh", "directory"}
    assert all(item["mode"] == "fixture" for item in body["items"])
    assert "not agent liveness" in " ".join(body["limitations"])

    viewer_headers = await _headers(client, soc_viewer)
    assert (await client.get("/api/v1/identities", headers=viewer_headers)).status_code == 200
    assert (await client.get("/api/v1/assets", headers=viewer_headers)).status_code == 200
    forbidden = await client.post(
        "/api/v1/integrations/validate",
        headers=viewer_headers,
        json={"kind": "directory"},
    )
    assert forbidden.status_code == 403
    assert forbidden.json()["error"]["code"] == "authz.function_denied"


async def test_directory_fixture_sync_is_idempotent(
    client: AsyncClient, soc_admin: OperatorAccount
) -> None:
    headers = await _headers(client, soc_admin)
    validate = await client.post(
        "/api/v1/integrations/validate", headers=headers, json={"kind": "directory"}
    )
    assert validate.status_code == 200
    assert validate.json()["detail"]["live_directory_checked"] is False

    first = await client.post(
        "/api/v1/integrations/sync", headers=headers, json={"kind": "directory"}
    )
    second = await client.post(
        "/api/v1/integrations/sync", headers=headers, json={"kind": "directory"}
    )
    assert first.status_code == 200
    assert second.status_code == 200
    assert first.json()["counts"]["identities_created"] == 3
    assert first.json()["counts"]["assets_created"] == 2
    assert second.json()["counts"]["identities_created"] == 0
    assert second.json()["counts"]["assets_created"] == 0

    async with async_session_factory() as session:
        identity_count = await session.scalar(select(func.count(Identity.id)))
        asset_count = await session.scalar(select(func.count(Asset.id)))
    assert identity_count == 3
    assert asset_count == 2


async def test_wazuh_fixture_ingest_creates_events_and_entity_links(
    client: AsyncClient, soc_admin: OperatorAccount
) -> None:
    headers = await _headers(client, soc_admin)
    response = await client.post(
        "/api/v1/integrations/ingest-fixture",
        headers=headers,
        json={"source_name": "fixture-wazuh-lab"},
    )
    assert response.status_code == 200
    body = response.json()
    assert body["data_class"] == "synthetic_fixture"
    assert body["accepted"] == 3
    assert body["malformed"] == 0
    assert "not lab-live" in " ".join(body["limitations"])

    repeat = await client.post(
        "/api/v1/integrations/ingest-fixture",
        headers=headers,
        json={"source_name": "fixture-wazuh-lab"},
    )
    assert repeat.status_code == 200
    assert repeat.json()["accepted"] == 0
    assert repeat.json()["duplicate"] == 3

    async with async_session_factory() as session:
        event_count = await session.scalar(select(func.count(NormalizedEvent.id)))
        linked_count = await session.scalar(
            select(func.count(NormalizedEvent.id)).where(NormalizedEvent.identity_id.is_not(None))
        )
    assert event_count == 3
    assert linked_count == 3


async def test_lab_live_ingestion_requires_current_authorization(
    client: AsyncClient, super_admin: OperatorAccount
) -> None:
    blocked = await client.post(
        "/api/v1/ingestion/events", headers=_COLLECTOR_HEADERS, json=_lab_live_batch("lab-live-1")
    )
    assert blocked.status_code == 409
    assert blocked.json()["error"]["code"] == "lab.authorization_required"

    headers = await _headers(client, super_admin)
    now = datetime.now(UTC)
    authorization = await client.post(
        "/api/v1/lab/authorizations",
        headers=headers,
        json={
            "lab_name": "Isolated AD Lab",
            "scope": {
                "domains": ["lab.example"],
                "hosts": ["fixture-wazuh-lab"],
                "source_types": ["wazuh"],
            },
            "authorized_by": "lab owner",
            "starts_at": (now - timedelta(minutes=1)).isoformat(),
            "expires_at": (now + timedelta(hours=1)).isoformat(),
            "notes": "Fixture authorization test",
        },
    )
    assert authorization.status_code == 201
    assert authorization.json()["is_current"] is True

    allowed = await client.post(
        "/api/v1/ingestion/events", headers=_COLLECTOR_HEADERS, json=_lab_live_batch("lab-live-2")
    )
    assert allowed.status_code == 201
    assert allowed.json()["accepted"] == 1

    authorization_id = authorization.json()["id"]
    revoked = await client.post(
        f"/api/v1/lab/authorizations/{authorization_id}/revoke", headers=headers
    )
    assert revoked.status_code == 200
    assert revoked.json()["status"] == "revoked"

    blocked_again = await client.post(
        "/api/v1/ingestion/events", headers=_COLLECTOR_HEADERS, json=_lab_live_batch("lab-live-3")
    )
    assert blocked_again.status_code == 409
    assert blocked_again.json()["error"]["code"] == "lab.authorization_required"


async def test_lab_authorization_requires_super_admin(
    client: AsyncClient, soc_admin: OperatorAccount
) -> None:
    headers = await _headers(client, soc_admin)
    now = datetime.now(UTC)
    response = await client.post(
        "/api/v1/lab/authorizations",
        headers=headers,
        json={
            "lab_name": "Isolated AD Lab",
            "scope": {"domains": [], "hosts": [], "source_types": []},
            "authorized_by": "lab owner",
            "starts_at": (now - timedelta(minutes=1)).isoformat(),
            "expires_at": (now + timedelta(hours=1)).isoformat(),
        },
    )
    assert response.status_code == 403
    assert response.json()["error"]["code"] == "authz.function_denied"


async def test_windows_endpoints_are_backed_by_assets(
    client: AsyncClient, soc_admin: OperatorAccount
) -> None:
    headers = await _headers(client, soc_admin)
    sync = await client.post(
        "/api/v1/integrations/sync", headers=headers, json={"kind": "directory"}
    )
    assert sync.status_code == 200
    response = await client.get("/api/v1/integrations/windows-endpoints", headers=headers)
    assert response.status_code == 200
    body = response.json()
    assert {item["hostname"] for item in body["items"]} == {"LAB-WIN-01", "LAB-DC-01"}
    assert all(item["event_count"] == 0 for item in body["items"])
