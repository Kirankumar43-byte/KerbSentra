from __future__ import annotations

import uuid
from datetime import timedelta

from httpx import AsyncClient
from sqlalchemy import select

from app.core.config import get_settings
from app.core.db import async_session_factory
from app.core.security import create_access_token
from app.core.time import utc_now
from app.models import AuditLog, AuthSession, User
from tests.conftest import OperatorAccount, login

settings = get_settings()


async def _latest_session(user_id: str) -> AuthSession:
    async with async_session_factory() as session:
        result = await session.execute(
            select(AuthSession)
            .where(AuthSession.user_id == uuid.UUID(user_id))
            .order_by(AuthSession.created_at.desc())
            .limit(1)
        )
        auth_session = result.scalar_one()
        return auth_session


async def _audit_actions() -> list[str]:
    async with async_session_factory() as session:
        result = await session.execute(select(AuditLog.action).order_by(AuditLog.created_at))
        return list(result.scalars().all())


async def _audit_for(action: str) -> list[AuditLog]:
    async with async_session_factory() as session:
        result = await session.execute(
            select(AuditLog).where(AuditLog.action == action).order_by(AuditLog.created_at)
        )
        return list(result.scalars().all())


async def test_login_returns_access_refresh_csrf_and_profile(
    client: AsyncClient, super_admin: OperatorAccount
) -> None:
    response = await client.post(
        "/api/v1/auth/login",
        json={"email": super_admin.email, "password": super_admin.password},
    )
    assert response.status_code == 200
    body = response.json()
    assert body["token_type"] == "bearer"
    assert body["expires_in"] == settings.access_token_ttl_seconds
    assert body["csrf_token"]
    assert body["access_token"]
    assert body["user"]["email"] == super_admin.email
    assert body["user"]["roles"] == ["Super Administrator"]
    assert set(body["user"]["permissions"]) == {
        "ai.configure",
        "ai.invoke",
        "ai.read",
        "alerts.feedback",
        "alerts.read",
        "analytics.replay",
        "assets.read",
        "audit.read",
        "events.raw.read",
        "events.read",
        "evidence.read",
        "evidence.write",
        "graph.read",
        "identities.read",
        "incidents.read",
        "incidents.write",
        "integrations.read",
        "integrations.sync",
        "integrations.write",
        "intel.read",
        "intel.write",
        "lab.authorize",
        "response.approve",
        "response.execute",
        "response.read",
        "response.request",
        "rules.read",
        "rules.replay",
        "rules.write",
        "sessions.read",
        "sessions.revoke",
        "telemetry.read",
        "users.read",
        "users.write",
    }
    assert "password" not in response.text.lower()
    assert client.cookies.get(settings.auth_cookie_name)


async def test_login_failures_are_indistinguishable(
    client: AsyncClient, super_admin: OperatorAccount
) -> None:
    unknown = await client.post(
        "/api/v1/auth/login",
        json={"email": "nobody@example.com", "password": "WrongPassword123!"},
    )
    wrong = await client.post(
        "/api/v1/auth/login",
        json={"email": super_admin.email, "password": "WrongPassword123!"},
    )
    assert unknown.status_code == wrong.status_code == 401
    assert unknown.json()["error"]["code"] == "auth.invalid_credentials"
    assert wrong.json()["error"]["code"] == "auth.invalid_credentials"
    assert unknown.json()["error"]["message"] == wrong.json()["error"]["message"]
    assert "nobody@example.com" not in unknown.text
    actions = await _audit_actions()
    assert actions.count("auth.login.failed") == 2


async def test_disabled_user_cannot_login(
    client: AsyncClient, super_admin: OperatorAccount
) -> None:
    async with async_session_factory() as session:
        result = await session.execute(select(User).where(User.id == uuid.UUID(super_admin.id)))
        user = result.scalar_one()
        user.disabled_at = utc_now()
        await session.commit()

    response = await client.post(
        "/api/v1/auth/login",
        json={"email": super_admin.email, "password": super_admin.password},
    )
    assert response.status_code == 401
    assert response.json()["error"]["code"] == "auth.invalid_credentials"


async def test_me_requires_valid_bearer_token(
    client: AsyncClient, super_admin: OperatorAccount
) -> None:
    missing = await client.get("/api/v1/auth/me")
    assert missing.status_code == 401
    assert missing.headers["WWW-Authenticate"] == "Bearer"

    garbage = await client.get(
        "/api/v1/auth/me",
        headers={"Authorization": "Bearer not-a-jwt"},
    )
    assert garbage.status_code == 401

    body = await login(client, super_admin.email, super_admin.password)
    valid = await client.get(
        "/api/v1/auth/me",
        headers={"Authorization": f"Bearer {body['access_token']}"},
    )
    assert valid.status_code == 200
    assert valid.json()["email"] == super_admin.email


async def test_logout_revokes_family_and_deletes_cookie(
    client: AsyncClient, super_admin: OperatorAccount
) -> None:
    body = await login(client, super_admin.email, super_admin.password)
    token = str(body["access_token"])
    headers = {"Authorization": f"Bearer {token}"}
    refresh_cookie = client.cookies.get(settings.auth_cookie_name)
    csrf = str(body["csrf_token"])

    assert (await client.get("/api/v1/auth/me", headers=headers)).status_code == 200
    logout = await client.post("/api/v1/auth/logout", headers=headers)
    assert logout.status_code == 200
    assert logout.json()["status"] == "logged_out"
    assert client.cookies.get(settings.auth_cookie_name) is None

    after_logout = await client.get("/api/v1/auth/me", headers=headers)
    assert after_logout.status_code == 401

    assert refresh_cookie
    client.cookies.clear()
    client.cookies.set(
        settings.auth_cookie_name,
        refresh_cookie,
        path="/api/v1/auth",
    )
    refresh = await client.post(
        "/api/v1/auth/refresh",
        headers={settings.csrf_header_name: csrf},
    )
    assert refresh.status_code == 401
    assert "auth.logout" in await _audit_actions()


async def test_refresh_rotates_and_reuse_revokes_family(
    client: AsyncClient, super_admin: OperatorAccount
) -> None:
    body = await login(client, super_admin.email, super_admin.password)
    old_refresh = client.cookies.get(settings.auth_cookie_name)
    old_csrf = str(body["csrf_token"])
    assert old_refresh

    rotated = await client.post(
        "/api/v1/auth/refresh",
        headers={settings.csrf_header_name: old_csrf},
    )
    assert rotated.status_code == 200
    new_refresh = client.cookies.get(settings.auth_cookie_name)
    new_csrf = str(rotated.json()["csrf_token"])
    assert new_refresh and new_refresh != old_refresh
    assert new_csrf != old_csrf

    client.cookies.clear()
    client.cookies.set(
        settings.auth_cookie_name,
        old_refresh,
        path="/api/v1/auth",
    )
    reuse = await client.post(
        "/api/v1/auth/refresh",
        headers={settings.csrf_header_name: old_csrf},
    )
    assert reuse.status_code == 401
    assert reuse.json()["error"]["code"] == "auth.refresh_invalid"
    assert "auth.refresh.reuse_detected" in await _audit_actions()

    assert new_refresh
    client.cookies.clear()
    client.cookies.set(
        settings.auth_cookie_name,
        new_refresh,
        path="/api/v1/auth",
    )
    successor = await client.post(
        "/api/v1/auth/refresh",
        headers={settings.csrf_header_name: new_csrf},
    )
    assert successor.status_code == 401


async def test_refresh_requires_matching_csrf(
    client: AsyncClient, super_admin: OperatorAccount
) -> None:
    body = await login(client, super_admin.email, super_admin.password)
    missing = await client.post("/api/v1/auth/refresh")
    assert missing.status_code == 403
    assert missing.json()["error"]["code"] == "auth.csrf_invalid"

    accepted = await client.post(
        "/api/v1/auth/refresh",
        headers={settings.csrf_header_name: str(body["csrf_token"])},
    )
    assert accepted.status_code == 200
    assert "auth.refresh.csrf_failed" in await _audit_actions()


async def test_expired_access_token_is_rejected(
    client: AsyncClient, super_admin: OperatorAccount
) -> None:
    await login(client, super_admin.email, super_admin.password)
    auth_session = await _latest_session(super_admin.id)
    expired_token, _ = create_access_token(
        uuid.UUID(super_admin.id),
        auth_session.id,
        now=utc_now() - timedelta(seconds=settings.access_token_ttl_seconds + 60),
    )
    response = await client.get(
        "/api/v1/auth/me",
        headers={"Authorization": f"Bearer {expired_token}"},
    )
    assert response.status_code == 401
    assert response.json()["error"]["code"] == "auth.token_invalid"


async def test_expired_refresh_token_is_rejected(
    client: AsyncClient, super_admin: OperatorAccount
) -> None:
    body = await login(client, super_admin.email, super_admin.password)
    auth_session = await _latest_session(super_admin.id)
    async with async_session_factory() as session:
        row = await session.get(AuthSession, auth_session.id)
        assert row is not None
        row.expires_at = utc_now() - timedelta(seconds=1)
        await session.commit()

    response = await client.post(
        "/api/v1/auth/refresh",
        headers={settings.csrf_header_name: str(body["csrf_token"])},
    )
    assert response.status_code == 401
    assert "auth.refresh.expired" in await _audit_actions()


async def test_login_rate_limit_returns_429(client: AsyncClient) -> None:
    for attempt in range(1, settings.login_rate_limit_attempts + 1):
        response = await client.post(
            "/api/v1/auth/login",
            json={"email": "rate.limit@example.com", "password": "WrongPassword123!"},
        )
        assert response.status_code == 401, attempt

    limited = await client.post(
        "/api/v1/auth/login",
        json={"email": "rate.limit@example.com", "password": "WrongPassword123!"},
    )
    assert limited.status_code == 429
    assert limited.json()["error"]["code"] == "auth.rate_limited"
    assert limited.headers["Retry-After"] == str(settings.login_rate_limit_window_seconds)


async def test_audit_has_request_id_and_password_hash_is_argon2id(
    client: AsyncClient, super_admin: OperatorAccount
) -> None:
    response = await client.post(
        "/api/v1/auth/login",
        json={"email": super_admin.email, "password": super_admin.password},
    )
    assert response.status_code == 200
    request_id = response.headers["X-Request-ID"]

    entries = await _audit_for("auth.login.succeeded")
    assert len(entries) == 1
    assert entries[0].request_id == request_id
    assert "password" not in entries[0].context

    async with async_session_factory() as session:
        result = await session.execute(select(User).where(User.id == uuid.UUID(super_admin.id)))
        user = result.scalar_one()
        assert user.password_hash.startswith("$argon2id$")
        assert user.password_hash != super_admin.password
