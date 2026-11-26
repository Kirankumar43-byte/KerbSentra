from __future__ import annotations

import re
import uuid
from dataclasses import dataclass
from typing import Any

import pytest
from httpx import AsyncClient
from sqlalchemy import select

from app.api.v1.router import api_router
from app.core.authorization import authorize_object
from app.core.db import async_session_factory
from app.core.time import utc_now
from app.models import AuditLog, AuthSession
from tests.conftest import OperatorAccount, bearer_headers, login

_DENIAL_CODE = "authz.function_denied"
_DENIED_ACTION = "authz.denied"


@dataclass(frozen=True)
class MatrixCase:
    group: str
    method: str
    path: str
    action: str
    payload: dict[str, Any] | None = None
    placeholder: str = "{id}"


_MATRIX = (
    MatrixCase("admin", "GET", "/api/v1/admin/users", "authz.function_denied"),
    MatrixCase("events", "GET", "/api/v1/events/{id}/raw", "authz.function_denied"),
    MatrixCase("rules", "POST", "/api/v1/rules/{id}/replay", "authz.function_denied", {}),
    MatrixCase(
        "alerts",
        "POST",
        "/api/v1/alerts/{id}/feedback",
        "authz.function_denied",
        {"label": "true_positive", "reason": "authorization matrix"},
    ),
    MatrixCase(
        "integrations",
        "POST",
        "/api/v1/integrations/validate",
        "authz.function_denied",
        {"kind": "wazuh"},
    ),
    MatrixCase("lab", "POST", "/api/v1/lab/authorizations/{id}/revoke", "authz.function_denied"),
    MatrixCase("analytics", "POST", "/api/v1/analytics/risk/recalculate", "authz.function_denied"),
    MatrixCase(
        "ai-investigation",
        "POST",
        "/api/v1/investigations",
        "authz.function_denied",
        {"subject_type": "identity", "subject_id": str(uuid.uuid4())},
    ),
    MatrixCase(
        "model-configuration",
        "PUT",
        "/api/v1/model-configurations/{id}",
        "authz.function_denied",
        {"enabled": False},
    ),
    MatrixCase(
        "incidents",
        "POST",
        "/api/v1/incidents/{id}/notes",
        "incident.write_denied",
        {"body": "authorization matrix"},
    ),
    MatrixCase("evidence", "POST", "/api/v1/evidence/{id}/verify", "evidence.write_denied"),
    MatrixCase(
        "response",
        "POST",
        "/api/v1/response/requests/{id}/decision",
        "response.approve_denied",
        {"decision": "approve"},
    ),
    MatrixCase(
        "intel",
        "POST",
        "/api/v1/intel/enrich",
        "intel.enrich_denied",
        {"indicator_type": "ip", "value": "192.0.2.10"},
    ),
    MatrixCase(
        "detection-feedback",
        "POST",
        "/api/v1/detection-feedback/{id}/review",
        "workbench.review_write_denied",
        {"decision": "reviewed"},
    ),
)

_EXCLUDED_GROUPS = {"health", "ready", "auth", "mfa", "ingestion"}


async def _headers(client: AsyncClient, account: OperatorAccount) -> dict[str, str]:
    payload = await login(client, account.email, account.password)
    return await bearer_headers(str(payload["access_token"]))


async def _audit_contexts(action: str) -> list[dict[str, Any]]:
    async with async_session_factory() as session:
        result = await session.execute(select(AuditLog.context).where(AuditLog.action == action))
        return [dict(row) for row in result.scalars().all()]


def _candidate_paths(router: Any, prefix: str = "") -> list[tuple[str, set[str]]]:
    candidates: list[tuple[str, set[str]]] = []
    for route in router.routes:
        include_context = getattr(route, "include_context", None)
        if include_context is not None:
            candidates.extend(
                _candidate_paths(
                    include_context.included_router,
                    f"{prefix}{include_context.prefix or ''}",
                )
            )
            continue
        path = getattr(route, "path", None)
        if path is None:
            continue
        candidates.append((f"{prefix}{path}", set(getattr(route, "methods", set()))))
    return candidates


def _unauthenticated_route_inventory() -> dict[str, str]:
    inventory: dict[str, str] = {}
    for path, methods in _candidate_paths(api_router):
        if not path.startswith("/api/v1/"):
            continue
        parts = path.split("/")
        group = parts[3] if len(parts) > 3 else ""
        if group in _EXCLUDED_GROUPS or "GET" not in methods:
            continue
        sample = re.sub(r"\{[^}]+\}", uuid.uuid4().hex, path)
        inventory.setdefault(group, sample)
    return inventory


def test_route_inventory_covers_implemented_groups() -> None:
    inventory = _unauthenticated_route_inventory()
    assert {"admin", "events", "rules", "incidents", "intel", "detection-workbench"} <= set(
        inventory
    )
    groups = {case.group for case in _MATRIX}
    assert len(groups) == len(_MATRIX)


@pytest.mark.parametrize("case", _MATRIX, ids=[case.group for case in _MATRIX])
async def test_function_denials_are_audited_with_stable_code(
    client: AsyncClient, soc_viewer: OperatorAccount, case: MatrixCase
) -> None:
    headers = await _headers(client, soc_viewer)
    path = case.path.replace(case.placeholder, uuid.uuid4().hex)
    kwargs: dict[str, Any] = {"headers": headers}
    if case.payload is not None:
        kwargs["json"] = case.payload
    response = await client.request(case.method, path, **kwargs)
    assert response.status_code == 403, response.text
    assert response.json()["error"]["code"] == _DENIAL_CODE
    contexts = await _audit_contexts(case.action)
    assert any(context.get("permission") for context in contexts)
    assert any(context.get("path") == path for context in contexts)


@pytest.mark.parametrize(("group", "path"), sorted(_unauthenticated_route_inventory().items()))
async def test_unauthenticated_route_groups_audit_without_credentials(
    client: AsyncClient, group: str, path: str
) -> None:
    response = await client.get(path)
    assert response.status_code == 401, (group, response.text)
    assert response.json()["error"]["code"] == "auth.token_invalid"
    contexts = await _audit_contexts(_DENIED_ACTION)
    assert any(context.get("path") == path for context in contexts)
    assert all(
        context.get("reason") in {"missing_credentials", "invalid_session"} for context in contexts
    )
    assert all("Bearer" not in str(context) for context in contexts)
    assert all("password" not in str(context).lower() for context in contexts)
    assert all("secret" not in str(context).lower() for context in contexts)


async def test_invalid_permission_name_is_denied_and_audited(
    client: AsyncClient,
    super_admin: OperatorAccount,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    import app.api.deps as deps

    async def invalid_permissions(_session: Any, _user_id: uuid.UUID) -> list[str]:
        return ["not.a.real.permission"]

    monkeypatch.setattr(deps, "get_permission_names", invalid_permissions)
    headers = await _headers(client, super_admin)
    response = await client.get("/api/v1/admin/users", headers=headers)
    assert response.status_code == 403
    assert response.json()["error"]["code"] == _DENIAL_CODE
    contexts = await _audit_contexts(_DENIAL_CODE)
    assert any(context.get("permission") == "users.read" for context in contexts)


async def test_revoked_session_is_unauthenticated_and_audited(
    client: AsyncClient, super_admin: OperatorAccount
) -> None:
    headers = await _headers(client, super_admin)
    async with async_session_factory() as session:
        session_id = (
            await session.scalars(
                select(AuthSession.id).where(AuthSession.user_id == uuid.UUID(super_admin.id))
            )
        ).first()
        assert session_id is not None
        auth_session = await session.get(AuthSession, session_id)
        assert auth_session is not None
        auth_session.revoked_at = utc_now()
        await session.commit()

    response = await client.get("/api/v1/auth/me", headers=headers)
    assert response.status_code == 401
    assert response.json()["error"]["code"] == "auth.token_invalid"
    contexts = await _audit_contexts(_DENIED_ACTION)
    assert any(context.get("reason") == "invalid_session" for context in contexts)


@pytest.mark.parametrize(
    ("method", "path", "payload"),
    [
        ("GET", "/api/v1/incidents", None),
        ("GET", "/api/v1/intel/status", None),
        ("GET", "/api/v1/detection-workbench", None),
    ],
)
async def test_authorized_success_responses_are_preserved(
    client: AsyncClient,
    super_admin: OperatorAccount,
    method: str,
    path: str,
    payload: dict[str, Any] | None,
) -> None:
    headers = await _headers(client, super_admin)
    response = await client.request(method, path, headers=headers, json=payload)
    assert response.status_code == 200, response.text


@pytest.mark.parametrize(
    ("method", "path", "payload"),
    [
        ("GET", "/api/v1/evidence/{id}/download", None),
        ("POST", "/api/v1/response/requests/{id}/decision", {"decision": "approve"}),
        (
            "POST",
            "/api/v1/incidents/{id}/investigations",
            {"subject_type": "identity", "subject_id": str(uuid.uuid4())},
        ),
    ],
)
async def test_object_not_found_is_stable_and_audited(
    client: AsyncClient,
    super_admin: OperatorAccount,
    method: str,
    path: str,
    payload: dict[str, Any] | None,
) -> None:
    headers = await _headers(client, super_admin)
    resolved = path.replace("{id}", uuid.uuid4().hex)
    response = await client.request(method, resolved, headers=headers, json=payload)
    assert response.status_code == 404, response.text
    assert response.json()["error"]["code"] == "authz.not_found"
    contexts = await _audit_contexts("authz.not_found")
    assert any(context.get("path") == resolved for context in contexts)


async def test_object_relationship_denial_is_audited_without_secrets() -> None:
    from types import SimpleNamespace

    async with async_session_factory() as session:
        actor = SimpleNamespace(
            user=SimpleNamespace(id=None),
            permissions=frozenset({"incidents.read"}),
        )
        secret = "secret-token-value-do-not-audit"

        async def load() -> object:
            return object()

        with pytest.raises(Exception) as raised:
            await authorize_object(
                session,
                actor=actor,
                permission="incidents.read",
                resource_type="incident",
                resource_id=uuid.uuid4(),
                load=load,
                relationship=lambda _resource, _actor: False,
                source_ip="192.0.2.10",
                path="/api/v1/incidents/relationship-test",
            )
        assert getattr(raised.value, "code", None) == "authz.object_denied"
        contexts = await _audit_contexts("authz.object_denied")
        assert contexts
        assert all(secret not in str(context) for context in contexts)
        assert all(context.get("reason") == "relationship_denied" for context in contexts)
