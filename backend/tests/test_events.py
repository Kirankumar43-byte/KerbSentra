from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from httpx import AsyncClient

from app.core.config import get_settings
from app.core.time import utc_now
from tests.conftest import OperatorAccount, bearer_headers, login

settings = get_settings()
FIXTURES = Path(__file__).parent / "fixtures"


async def _headers(client: AsyncClient, account: OperatorAccount) -> dict[str, str]:
    body = await login(client, account.email, account.password)
    return await bearer_headers(str(body["access_token"]))


async def _ingest_one(client: AsyncClient, source_name: str) -> str:
    value = json.loads((FIXTURES / "windows_security_4624.json").read_text(encoding="utf-8"))
    value["event_id"] = f"{source_name}-event"
    value["recorded_at"] = utc_now().isoformat()
    payload: dict[str, Any] = {
        "source_name": source_name,
        "source_type": "windows_event_log",
        "data_class": "synthetic_fixture",
        "events": [value],
    }
    response = await client.post(
        "/api/v1/ingestion/events",
        headers={
            "X-Collector-Token": settings.ingestion_shared_secret.get_secret_value(),
            "Idempotency-Key": f"{source_name}-batch",
        },
        json=payload,
    )
    assert response.status_code == 201
    return str(response.json()["items"][0]["normalized_event_id"])


async def test_event_permissions_separate_read_from_raw_payload_access(
    client: AsyncClient, super_admin: OperatorAccount, soc_viewer: OperatorAccount
) -> None:
    event_id = await _ingest_one(client, "lab-win-01-permissions")

    unauthenticated = await client.get("/api/v1/events")
    assert unauthenticated.status_code == 401

    viewer_headers = await _headers(client, soc_viewer)
    listed = await client.get("/api/v1/events", headers=viewer_headers)
    assert listed.status_code == 200
    assert len(listed.json()["items"]) == 1

    detail = await client.get(f"/api/v1/events/{event_id}", headers=viewer_headers)
    assert detail.status_code == 200
    assert detail.json()["event"]["id"] == event_id

    forbidden = await client.get(f"/api/v1/events/{event_id}/raw", headers=viewer_headers)
    assert forbidden.status_code == 403

    admin_headers = await _headers(client, super_admin)
    admin_raw = await client.get(f"/api/v1/events/{event_id}/raw", headers=admin_headers)
    assert admin_raw.status_code == 200
    assert admin_raw.json()["payload"]["event_id"] == "lab-win-01-permissions-event"

    missing = await client.get(
        "/api/v1/events/00000000-0000-4000-8000-000000000000", headers=admin_headers
    )
    assert missing.status_code == 404
    assert missing.json()["error"]["code"] == "event_not_found"


async def test_invalid_cursor_is_rejected(
    client: AsyncClient, super_admin: OperatorAccount
) -> None:
    await _ingest_one(client, "lab-win-01-cursor")
    headers = await _headers(client, super_admin)
    response = await client.get("/api/v1/events", headers=headers, params={"cursor": "not-base64"})
    assert response.status_code == 400
    assert response.json()["error"]["code"] == "invalid_cursor"
