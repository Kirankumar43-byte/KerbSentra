from __future__ import annotations

import base64
import hmac
import struct
import uuid
from datetime import UTC, datetime, timedelta
from typing import Any

import pytest
from httpx import AsyncClient
from sqlalchemy import select

from app.core.config import get_settings
from app.core.db import async_session_factory
from app.core.rate_limit import reset_rate_limiter
from app.core.security import create_mfa_challenge_token
from app.core.time import utc_now
from app.models import AuditLog, MfaCredential, MfaRecoveryCode, User
from tests.conftest import OperatorAccount, login

settings = get_settings()


def _totp_at(secret: str, step: int = 0) -> str:
    key = base64.b32decode(secret + "=" * (-len(secret) % 8))
    counter = int(datetime.now(UTC).timestamp()) // settings.mfa_totp_period_seconds + step
    digest = hmac.new(key, counter.to_bytes(8, "big"), "sha1").digest()
    offset = digest[-1] & 0x0F
    value = struct.unpack(">I", digest[offset : offset + 4])[0] & 0x7FFFFFFF
    return f"{value % 1_000_000:06d}"


def _totp(secret: str) -> str:
    return _totp_at(secret)


def _invalid_totp(secret: str) -> str:
    accepted = {
        _totp_at(secret, step)
        for step in range(-settings.mfa_totp_skew_steps, settings.mfa_totp_skew_steps + 1)
    }
    candidates = (f"{index:06d}" for index in range(1_000_000))
    return next(candidate for candidate in candidates if candidate not in accepted)


def _bearer(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


async def _login(client: AsyncClient, email: str, password: str) -> dict[str, Any]:
    await reset_rate_limiter()
    return await login(client, email, password)


async def _credential(user_id: str) -> MfaCredential | None:
    async with async_session_factory() as session:
        return await session.scalar(
            select(MfaCredential).where(MfaCredential.user_id == uuid.UUID(user_id))
        )


async def _user(user_id: str) -> User:
    async with async_session_factory() as session:
        result = await session.execute(select(User).where(User.id == uuid.UUID(user_id)))
        return result.scalar_one()


async def _recovery_codes(user_id: str) -> list[MfaRecoveryCode]:
    async with async_session_factory() as session:
        result = await session.execute(
            select(MfaRecoveryCode).where(MfaRecoveryCode.user_id == uuid.UUID(user_id))
        )
        return list(result.scalars().all())


async def _audit_contexts(action: str) -> list[dict[str, Any]]:
    async with async_session_factory() as session:
        result = await session.execute(select(AuditLog.context).where(AuditLog.action == action))
        return [dict(row) for row in result.scalars().all()]


async def _all_audit_text() -> str:
    async with async_session_factory() as session:
        result = await session.execute(select(AuditLog.context))
        return repr([dict(row) for row in result.scalars().all()])


async def _enroll_and_activate(
    client: AsyncClient, token: str, password: str
) -> tuple[str, list[str]]:
    enrolled = await client.post(
        "/api/v1/auth/mfa/enroll",
        headers=_bearer(token),
        json={"password": password},
    )
    assert enrolled.status_code == 200, enrolled.text
    body = enrolled.json()
    secret = str(body["secret"])
    codes = [str(code) for code in body["recovery_codes"]]
    activated = await client.post(
        "/api/v1/auth/mfa/activate",
        headers=_bearer(token),
        json={"code": _totp(secret)},
    )
    assert activated.status_code == 200, activated.text
    return secret, codes


async def _complete_totp_challenge(
    client: AsyncClient, email: str, password: str, secret: str
) -> tuple[dict[str, Any], dict[str, Any]]:
    challenge = await _login(client, email, password)
    assert "challenge_token" in challenge
    completed = await client.post(
        "/api/v1/auth/mfa/challenge",
        json={
            "challenge_token": challenge["challenge_token"],
            "code": _totp(secret),
        },
    )
    assert completed.status_code == 200, completed.text
    return challenge, completed.json()


async def test_non_mfa_login_response_is_unchanged(
    client: AsyncClient, super_admin: OperatorAccount
) -> None:
    body = await _login(client, super_admin.email, super_admin.password)
    assert set(body) == {
        "access_token",
        "token_type",
        "expires_in",
        "csrf_token",
        "user",
    }
    assert body["token_type"] == "bearer"
    assert body["expires_in"] == settings.access_token_ttl_seconds
    assert body["access_token"]
    assert body["csrf_token"]
    assert body["user"]["email"] == super_admin.email
    assert body["user"]["mfa_enabled"] is False
    assert body["user"]["mfa_required"] is False
    assert "challenge_token" not in body
    assert client.cookies.get(settings.auth_cookie_name)


async def test_challenge_issued_without_tokens_or_cookie(
    client: AsyncClient, super_admin: OperatorAccount
) -> None:
    initial = await _login(client, super_admin.email, super_admin.password)
    secret, _ = await _enroll_and_activate(
        client, str(initial["access_token"]), super_admin.password
    )
    assert secret
    client.cookies.clear()

    challenge = await _login(client, super_admin.email, super_admin.password)
    assert set(challenge) == {
        "mfa_required",
        "challenge_token",
        "expires_at",
        "allowed_methods",
    }
    assert challenge["mfa_required"] is True
    assert challenge["allowed_methods"] == ["totp", "recovery_code"]
    assert challenge["challenge_token"]
    assert client.cookies.get(settings.auth_cookie_name) is None
    expires_at = datetime.fromisoformat(str(challenge["expires_at"]).replace("Z", "+00:00"))
    remaining = expires_at - utc_now()
    assert timedelta(seconds=settings.mfa_challenge_ttl_seconds - 30) < remaining
    assert remaining <= timedelta(seconds=settings.mfa_challenge_ttl_seconds)


async def test_challenge_token_is_rejected_by_protected_route(
    client: AsyncClient, super_admin: OperatorAccount
) -> None:
    initial = await _login(client, super_admin.email, super_admin.password)
    secret, _ = await _enroll_and_activate(
        client, str(initial["access_token"]), super_admin.password
    )
    challenge = await _login(client, super_admin.email, super_admin.password)
    response = await client.get(
        "/api/v1/auth/me",
        headers=_bearer(str(challenge["challenge_token"])),
    )
    assert response.status_code == 401
    assert response.json()["error"]["code"] == "auth.token_invalid"
    assert secret not in response.text


async def test_successful_totp_challenge_issues_normal_session(
    client: AsyncClient, super_admin: OperatorAccount
) -> None:
    initial = await _login(client, super_admin.email, super_admin.password)
    secret, _ = await _enroll_and_activate(
        client, str(initial["access_token"]), super_admin.password
    )
    _, body = await _complete_totp_challenge(
        client, super_admin.email, super_admin.password, secret
    )
    assert set(body) == {
        "access_token",
        "token_type",
        "expires_in",
        "csrf_token",
        "user",
    }
    assert body["token_type"] == "bearer"
    assert body["user"]["mfa_enabled"] is True
    assert client.cookies.get(settings.auth_cookie_name)
    me = await client.get("/api/v1/auth/me", headers=_bearer(str(body["access_token"])))
    assert me.status_code == 200
    credential = await _credential(super_admin.id)
    assert credential is not None
    assert credential.last_used_at is not None


async def test_invalid_totp_is_audited_and_fails(
    client: AsyncClient, super_admin: OperatorAccount
) -> None:
    initial = await _login(client, super_admin.email, super_admin.password)
    secret, _ = await _enroll_and_activate(
        client, str(initial["access_token"]), super_admin.password
    )
    challenge = await _login(client, super_admin.email, super_admin.password)
    wrong = _invalid_totp(secret)
    client.cookies.clear()
    response = await client.post(
        "/api/v1/auth/mfa/challenge",
        json={"challenge_token": challenge["challenge_token"], "code": wrong},
    )
    assert response.status_code == 401
    assert response.json()["error"]["code"] == "auth.mfa_invalid_code"
    assert client.cookies.get(settings.auth_cookie_name) is None
    assert {"reason": "invalid_code"} in await _audit_contexts("auth.mfa_challenge_failed")
    audit_text = await _all_audit_text()
    assert wrong not in audit_text
    assert secret not in audit_text


async def test_recovery_code_succeeds_once_and_cannot_be_reused(
    client: AsyncClient, super_admin: OperatorAccount
) -> None:
    initial = await _login(client, super_admin.email, super_admin.password)
    _, codes = await _enroll_and_activate(
        client, str(initial["access_token"]), super_admin.password
    )
    first_challenge = await _login(client, super_admin.email, super_admin.password)
    first = await client.post(
        "/api/v1/auth/mfa/challenge",
        json={
            "challenge_token": first_challenge["challenge_token"],
            "recovery_code": codes[0],
        },
    )
    assert first.status_code == 200, first.text
    assert client.cookies.get(settings.auth_cookie_name)

    second_challenge = await _login(client, super_admin.email, super_admin.password)
    reused = await client.post(
        "/api/v1/auth/mfa/challenge",
        json={
            "challenge_token": second_challenge["challenge_token"],
            "recovery_code": codes[0],
        },
    )
    assert reused.status_code == 401
    assert reused.json()["error"]["code"] == "auth.mfa_recovery_invalid"
    assert await _audit_contexts("auth.mfa_recovery_used") == [{"method": "recovery_code"}]
    assert {"reason": "recovery_invalid"} in await _audit_contexts("auth.mfa_challenge_failed")
    rows = await _recovery_codes(super_admin.id)
    assert len([row for row in rows if row.used_at is not None]) == 1
    assert codes[0] not in await _all_audit_text()


async def test_enrollment_activation_and_status(
    client: AsyncClient, super_admin: OperatorAccount
) -> None:
    initial = await _login(client, super_admin.email, super_admin.password)
    token = str(initial["access_token"])
    headers = _bearer(token)

    before = await client.get("/api/v1/auth/mfa/status", headers=headers)
    assert before.status_code == 200
    assert before.json() == {
        "enabled": False,
        "required": False,
        "pending": False,
        "recovery_codes_remaining": 0,
    }

    enrolled = await client.post(
        "/api/v1/auth/mfa/enroll",
        headers=headers,
        json={"password": super_admin.password},
    )
    assert enrolled.status_code == 200, enrolled.text
    body = enrolled.json()
    secret = str(body["secret"])
    codes = [str(code) for code in body["recovery_codes"]]
    assert len(secret) >= 32
    assert str(body["uri"]).startswith("otpauth://totp/")
    assert len(codes) == settings.mfa_recovery_code_count
    assert {"method": "totp"} in await _audit_contexts("auth.mfa_enroll_started")

    credential = await _credential(super_admin.id)
    assert credential is not None
    assert credential.status == "pending"
    assert secret not in credential.encrypted_secret
    assert credential.secret_ref
    assert credential.credential_metadata["algorithm"] == "SHA1"

    pending = await client.get("/api/v1/auth/mfa/status", headers=headers)
    assert pending.json() == {
        "enabled": False,
        "required": False,
        "pending": True,
        "recovery_codes_remaining": settings.mfa_recovery_code_count,
    }

    wrong = await client.post(
        "/api/v1/auth/mfa/activate",
        headers=headers,
        json={"code": _invalid_totp(secret)},
    )
    assert wrong.status_code == 401
    assert wrong.json()["error"]["code"] == "auth.mfa_invalid_code"

    activated = await client.post(
        "/api/v1/auth/mfa/activate",
        headers=headers,
        json={"code": _totp(secret)},
    )
    assert activated.status_code == 200, activated.text
    assert activated.json() == {"enabled": True, "required": False, "pending": False}
    assert await _audit_contexts("auth.mfa_activated") == [{"method": "totp"}]

    after = await client.get("/api/v1/auth/mfa/status", headers=headers)
    assert after.json() == {
        "enabled": True,
        "required": False,
        "pending": False,
        "recovery_codes_remaining": settings.mfa_recovery_code_count,
    }


async def test_disable_clears_credential_and_recovery_codes(
    client: AsyncClient, super_admin: OperatorAccount
) -> None:
    initial = await _login(client, super_admin.email, super_admin.password)
    secret, _ = await _enroll_and_activate(
        client, str(initial["access_token"]), super_admin.password
    )
    _, completed = await _complete_totp_challenge(
        client, super_admin.email, super_admin.password, secret
    )
    headers = _bearer(str(completed["access_token"]))

    wrong_password = await client.post(
        "/api/v1/auth/mfa/disable",
        headers=headers,
        json={"password": "WrongPassword123!", "code": _totp(secret)},
    )
    assert wrong_password.status_code == 403
    assert wrong_password.json()["error"]["code"] == "auth.mfa_disable_denied"

    disabled = await client.post(
        "/api/v1/auth/mfa/disable",
        headers=headers,
        json={"password": super_admin.password, "code": _totp(secret)},
    )
    assert disabled.status_code == 200, disabled.text
    assert disabled.json() == {"enabled": False, "disabled": True}
    assert await _audit_contexts("auth.mfa_disabled") == [{"method": "totp"}]

    status = await client.get("/api/v1/auth/mfa/status", headers=headers)
    assert status.json()["enabled"] is False
    assert status.json()["recovery_codes_remaining"] == 0
    user = await _user(super_admin.id)
    assert user.mfa_enabled is False
    assert user.mfa_disabled_at is not None
    credential = await _credential(super_admin.id)
    assert credential is not None
    assert credential.status == "disabled"
    assert credential.encrypted_secret == ""
    assert await _recovery_codes(super_admin.id) == []

    password_only = await _login(client, super_admin.email, super_admin.password)
    assert "access_token" in password_only


async def test_admin_reset_requires_users_write_and_denies_self(
    client: AsyncClient,
    super_admin: OperatorAccount,
    soc_admin: OperatorAccount,
    soc_viewer: OperatorAccount,
) -> None:
    admin_login = await _login(client, super_admin.email, super_admin.password)
    viewer_login = await _login(client, soc_viewer.email, soc_viewer.password)
    target_login = await _login(client, soc_admin.email, soc_admin.password)
    admin_headers = _bearer(str(admin_login["access_token"]))
    viewer_headers = _bearer(str(viewer_login["access_token"]))
    target_headers = _bearer(str(target_login["access_token"]))

    denied = await client.post(
        f"/api/v1/admin/users/{soc_admin.id}/mfa/reset",
        headers=viewer_headers,
        json={"reason": "viewer attempt", "require_mfa": False},
    )
    assert denied.status_code == 403

    self_reset = await client.post(
        f"/api/v1/admin/users/{super_admin.id}/mfa/reset",
        headers=admin_headers,
        json={"reason": "self attempt", "require_mfa": False},
    )
    assert self_reset.status_code == 403
    assert self_reset.json()["error"]["code"] == "authz.object_denied"

    no_credential = await client.post(
        f"/api/v1/admin/users/{soc_admin.id}/mfa/reset",
        headers=admin_headers,
        json={"reason": "enforce without credential", "require_mfa": True},
    )
    assert no_credential.status_code == 409
    assert no_credential.json()["error"]["code"] == "auth.mfa_reset_denied"

    secret, _ = await _enroll_and_activate(
        client, str(target_login["access_token"]), soc_admin.password
    )
    required = await client.post(
        f"/api/v1/admin/users/{soc_admin.id}/mfa/reset",
        headers=admin_headers,
        json={"reason": "enforce policy", "require_mfa": True},
    )
    assert required.status_code == 200, required.text
    assert required.json()["required"] is True
    assert required.json()["enabled"] is True
    status = await client.get("/api/v1/auth/mfa/status", headers=target_headers)
    assert status.json()["required"] is True

    self_disable = await client.post(
        "/api/v1/auth/mfa/disable",
        headers=target_headers,
        json={"password": soc_admin.password, "code": _totp(secret)},
    )
    assert self_disable.status_code == 403
    assert self_disable.json()["error"]["code"] == "auth.mfa_disable_denied"

    reset = await client.post(
        f"/api/v1/admin/users/{soc_admin.id}/mfa/reset",
        headers=admin_headers,
        json={"reason": "operator requested reset", "require_mfa": False},
    )
    assert reset.status_code == 200, reset.text
    assert reset.json()["enabled"] is False
    assert reset.json()["required"] is False
    assert reset.json()["revoked_sessions"] >= 1
    revoked_status = await client.get("/api/v1/auth/mfa/status", headers=target_headers)
    assert revoked_status.status_code == 401
    contexts = await _audit_contexts("auth.mfa_reset")
    assert {"mode": "require", "mfa_required": True} in contexts
    assert any(context.get("mode") == "reset" for context in contexts)
    assert "enforce policy" not in await _all_audit_text()


async def test_no_secret_material_leaks_to_api_or_audit(
    client: AsyncClient, super_admin: OperatorAccount
) -> None:
    initial = await _login(client, super_admin.email, super_admin.password)
    secret, codes = await _enroll_and_activate(
        client, str(initial["access_token"]), super_admin.password
    )
    challenge = await _login(client, super_admin.email, super_admin.password)
    _, completed = await _complete_totp_challenge(
        client, super_admin.email, super_admin.password, secret
    )
    refresh_token = str(client.cookies.get(settings.auth_cookie_name))
    sensitive = [
        secret,
        *codes,
        str(challenge["challenge_token"]),
        str(completed["access_token"]),
        str(completed["csrf_token"]),
        refresh_token,
    ]
    audit_text = await _all_audit_text()
    for value in sensitive:
        assert value not in audit_text

    audit_response = await client.get(
        "/api/v1/admin/audit",
        headers=_bearer(str(completed["access_token"])),
        params={"action": "auth.mfa_enroll_started"},
    )
    assert audit_response.status_code == 200
    for value in sensitive:
        assert value not in audit_response.text


async def test_mfa_rate_limit_returns_429_with_retry_after(
    client: AsyncClient, super_admin: OperatorAccount, monkeypatch: pytest.MonkeyPatch
) -> None:
    initial = await _login(client, super_admin.email, super_admin.password)
    secret, _ = await _enroll_and_activate(
        client, str(initial["access_token"]), super_admin.password
    )
    challenge = await _login(client, super_admin.email, super_admin.password)
    monkeypatch.setattr(settings, "mfa_rate_limit_attempts", 2)
    wrong = _invalid_totp(secret)
    for _ in range(2):
        response = await client.post(
            "/api/v1/auth/mfa/challenge",
            json={"challenge_token": challenge["challenge_token"], "code": wrong},
        )
        assert response.status_code == 401
    limited = await client.post(
        "/api/v1/auth/mfa/challenge",
        json={"challenge_token": challenge["challenge_token"], "code": wrong},
    )
    assert limited.status_code == 429
    assert limited.json()["error"]["code"] == "auth.mfa_rate_limited"
    assert limited.headers["Retry-After"] == str(settings.mfa_rate_limit_window_seconds)
    assert {"control": "mfa"} in await _audit_contexts("ratelimit.exceeded")
    assert wrong not in await _all_audit_text()


async def test_status_and_recovery_code_regeneration(
    client: AsyncClient, super_admin: OperatorAccount
) -> None:
    initial = await _login(client, super_admin.email, super_admin.password)
    secret, old_codes = await _enroll_and_activate(
        client, str(initial["access_token"]), super_admin.password
    )
    _, completed = await _complete_totp_challenge(
        client, super_admin.email, super_admin.password, secret
    )
    headers = _bearer(str(completed["access_token"]))

    regenerated = await client.post(
        "/api/v1/auth/mfa/recovery-codes/regenerate",
        headers=headers,
        json={"code": _totp(secret)},
    )
    assert regenerated.status_code == 200, regenerated.text
    new_codes = [str(code) for code in regenerated.json()["recovery_codes"]]
    assert len(new_codes) == settings.mfa_recovery_code_count
    assert set(new_codes) != set(old_codes)
    status = await client.get("/api/v1/auth/mfa/status", headers=headers)
    assert status.json()["recovery_codes_remaining"] == settings.mfa_recovery_code_count

    old_challenge = await _login(client, super_admin.email, super_admin.password)
    stale = await client.post(
        "/api/v1/auth/mfa/challenge",
        json={
            "challenge_token": old_challenge["challenge_token"],
            "recovery_code": old_codes[0],
        },
    )
    assert stale.status_code == 401
    assert stale.json()["error"]["code"] == "auth.mfa_recovery_invalid"

    new_challenge = await _login(client, super_admin.email, super_admin.password)
    fresh = await client.post(
        "/api/v1/auth/mfa/challenge",
        json={
            "challenge_token": new_challenge["challenge_token"],
            "recovery_code": new_codes[0],
        },
    )
    assert fresh.status_code == 200, fresh.text


async def test_expired_challenge_is_rejected(
    client: AsyncClient, super_admin: OperatorAccount
) -> None:
    initial = await _login(client, super_admin.email, super_admin.password)
    secret, _ = await _enroll_and_activate(
        client, str(initial["access_token"]), super_admin.password
    )
    expired_token, _ = create_mfa_challenge_token(
        uuid.UUID(super_admin.id),
        now=utc_now() - timedelta(seconds=settings.mfa_challenge_ttl_seconds + 60),
    )
    response = await client.post(
        "/api/v1/auth/mfa/challenge",
        json={"challenge_token": expired_token, "code": _totp(secret)},
    )
    assert response.status_code == 401
    assert response.json()["error"]["code"] == "auth.mfa_challenge_expired"
    assert {"reason": "challenge_invalid"} in await _audit_contexts("auth.mfa_challenge_failed")


async def test_enrollment_is_denied_while_mfa_is_active(
    client: AsyncClient, super_admin: OperatorAccount
) -> None:
    initial = await _login(client, super_admin.email, super_admin.password)
    await _enroll_and_activate(client, str(initial["access_token"]), super_admin.password)
    denied = await client.post(
        "/api/v1/auth/mfa/enroll",
        headers=_bearer(str(initial["access_token"])),
        json={"password": super_admin.password},
    )
    assert denied.status_code == 409
    assert denied.json()["error"]["code"] == "auth.mfa_enroll_denied"
