from __future__ import annotations

import uuid
from dataclasses import dataclass
from datetime import datetime, timedelta

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.errors import AppError
from app.core.rate_limit import enforce_login_rate_limit
from app.core.security import (
    create_access_token,
    dummy_password_hash,
    generate_csrf_token,
    generate_refresh_token,
    hash_token,
    token_hash_matches,
    verify_password,
)
from app.core.time import utc_now
from app.models import AuthSession, User
from app.schemas.auth import UserView
from app.schemas.mfa import MfaChallengeResponse
from app.services.audit import write_audit
from app.services.users import build_user_view, get_user_by_email, get_user_by_id

settings = get_settings()


@dataclass(frozen=True)
class AuthResult:
    access_token: str
    expires_in: int
    csrf_token: str
    refresh_token: str
    user: UserView


def _new_session(
    *,
    user: User,
    family_id: uuid.UUID,
    now: datetime,
    client_ip: str | None,
    user_agent: str | None,
) -> tuple[AuthSession, str, str]:
    raw_refresh = generate_refresh_token()
    raw_csrf = generate_csrf_token()
    auth_session = AuthSession(
        id=uuid.uuid4(),
        user_id=user.id,
        refresh_token_hash=hash_token(raw_refresh),
        csrf_token_hash=hash_token(raw_csrf),
        family_id=family_id,
        ip_address=client_ip,
        user_agent=(user_agent or "")[: settings.session_user_agent_max_length] or None,
        expires_at=now,
        last_used_at=now,
    )
    return auth_session, raw_refresh, raw_csrf


async def issue_session(
    session: AsyncSession,
    *,
    user: User,
    client_ip: str,
    user_agent: str | None,
    now: datetime | None = None,
) -> AuthResult:
    issued_at = now or utc_now()
    auth_session, raw_refresh, raw_csrf = _new_session(
        user=user,
        family_id=uuid.uuid4(),
        now=issued_at,
        client_ip=client_ip,
        user_agent=user_agent,
    )
    auth_session.expires_at = issued_at + _refresh_ttl()
    session.add(auth_session)
    await session.flush()

    access_token, expires_in = create_access_token(user.id, auth_session.id, now=issued_at)
    view = await build_user_view(session, user)
    await write_audit(
        session,
        action="auth.login.succeeded",
        actor_user_id=user.id,
        source_ip=client_ip,
        target_type="session",
        target_id=auth_session.id,
        context={"family_id": str(auth_session.family_id)},
    )
    await session.commit()
    return AuthResult(
        access_token=access_token,
        expires_in=expires_in,
        csrf_token=raw_csrf,
        refresh_token=raw_refresh,
        user=view,
    )


async def login(
    session: AsyncSession,
    *,
    email: str,
    password: str,
    client_ip: str,
    user_agent: str | None,
) -> AuthResult | MfaChallengeResponse:
    normalized = email.strip().lower()
    await enforce_login_rate_limit(client_ip, normalized)
    user = await get_user_by_email(session, normalized)

    if user is None:
        verify_password(password, dummy_password_hash())
        await write_audit(
            session,
            action="auth.login.failed",
            actor_type="system",
            source_ip=client_ip,
            context={"email": normalized, "reason": "unknown_user"},
        )
        await session.commit()
        raise AppError(401, "auth.invalid_credentials", "invalid email or password")

    password_ok = verify_password(password, user.password_hash)
    if not password_ok:
        await write_audit(
            session,
            action="auth.login.failed",
            actor_type="user",
            actor_user_id=user.id,
            source_ip=client_ip,
            context={"email": normalized, "reason": "bad_password"},
        )
        await session.commit()
        raise AppError(401, "auth.invalid_credentials", "invalid email or password")

    if user.disabled_at is not None:
        await write_audit(
            session,
            action="auth.login.failed",
            actor_type="user",
            actor_user_id=user.id,
            source_ip=client_ip,
            context={"email": normalized, "reason": "disabled_user"},
        )
        await session.commit()
        raise AppError(401, "auth.invalid_credentials", "invalid email or password")

    from app.services.mfa import build_challenge_response, get_active_credential

    if await get_active_credential(session, user.id) is not None:
        return build_challenge_response(user.id)
    return await issue_session(
        session,
        user=user,
        client_ip=client_ip,
        user_agent=user_agent,
    )


async def refresh(
    session: AsyncSession,
    *,
    refresh_token: str,
    csrf_token: str | None,
    client_ip: str,
    user_agent: str | None,
) -> AuthResult:
    digest = hash_token(refresh_token)
    result = await session.execute(
        select(AuthSession).where(AuthSession.refresh_token_hash == digest).with_for_update()
    )
    auth_session = result.scalar_one_or_none()
    now = utc_now()

    if auth_session is None:
        await write_audit(
            session,
            action="auth.refresh.invalid",
            actor_type="system",
            source_ip=client_ip,
            context={"reason": "unknown_token"},
        )
        await session.commit()
        raise _refresh_error()

    if auth_session.revoked_at is not None or auth_session.reuse_detected_at is not None:
        await _handle_reuse(session, auth_session, now, client_ip)
        raise _refresh_error()

    if auth_session.expires_at <= now:
        await write_audit(
            session,
            action="auth.refresh.expired",
            actor_user_id=auth_session.user_id,
            source_ip=client_ip,
            target_type="session",
            target_id=auth_session.id,
            context={"family_id": str(auth_session.family_id)},
        )
        await session.commit()
        raise _refresh_error()

    if not csrf_token or not token_hash_matches(csrf_token, auth_session.csrf_token_hash):
        await write_audit(
            session,
            action="auth.refresh.csrf_failed",
            actor_user_id=auth_session.user_id,
            source_ip=client_ip,
            target_type="session",
            target_id=auth_session.id,
            context={"family_id": str(auth_session.family_id)},
        )
        await session.commit()
        raise AppError(403, "auth.csrf_invalid", "CSRF validation failed")

    user = await get_user_by_id(session, auth_session.user_id)
    if user is None or user.disabled_at is not None:
        await _revoke_family(session, auth_session.family_id, now)
        await write_audit(
            session,
            action="auth.refresh.disabled_user",
            actor_user_id=auth_session.user_id,
            source_ip=client_ip,
            target_type="session",
            target_id=auth_session.id,
            context={"family_id": str(auth_session.family_id)},
        )
        await session.commit()
        raise _refresh_error()

    new_session, raw_refresh, raw_csrf = _new_session(
        user=user,
        family_id=auth_session.family_id,
        now=now,
        client_ip=client_ip,
        user_agent=user_agent,
    )
    new_session.expires_at = now + _refresh_ttl()
    session.add(new_session)
    await session.flush()

    auth_session.revoked_at = now
    auth_session.last_used_at = now
    auth_session.replaced_by_session_id = new_session.id
    await session.flush()

    access_token, expires_in = create_access_token(user.id, new_session.id, now=now)
    view = await build_user_view(session, user)
    await write_audit(
        session,
        action="auth.refresh.rotated",
        actor_user_id=user.id,
        source_ip=client_ip,
        target_type="session",
        target_id=new_session.id,
        context={
            "family_id": str(new_session.family_id),
            "replaced_session_id": str(auth_session.id),
        },
    )
    await session.commit()
    return AuthResult(
        access_token=access_token,
        expires_in=expires_in,
        csrf_token=raw_csrf,
        refresh_token=raw_refresh,
        user=view,
    )


async def logout(
    session: AsyncSession,
    *,
    user_id: uuid.UUID,
    family_id: uuid.UUID,
    client_ip: str,
) -> None:
    now = utc_now()
    revoked = await _revoke_family(session, family_id, now)
    await write_audit(
        session,
        action="auth.logout",
        actor_user_id=user_id,
        source_ip=client_ip,
        target_type="session_family",
        target_id=family_id,
        context={"revoked_sessions": revoked},
    )
    await session.commit()


async def _handle_reuse(
    session: AsyncSession,
    auth_session: AuthSession,
    now: datetime,
    client_ip: str,
) -> None:
    auth_session.reuse_detected_at = now
    await _revoke_family(session, auth_session.family_id, now)
    await write_audit(
        session,
        action="auth.refresh.reuse_detected",
        actor_user_id=auth_session.user_id,
        source_ip=client_ip,
        target_type="session_family",
        target_id=auth_session.family_id,
        context={"session_id": str(auth_session.id)},
    )
    await session.commit()


async def _revoke_family(
    session: AsyncSession,
    family_id: uuid.UUID,
    now: datetime,
) -> int:
    result = await session.execute(select(AuthSession).where(AuthSession.family_id == family_id))
    revoked = 0
    for row in result.scalars().all():
        if row.revoked_at is None:
            row.revoked_at = now
            revoked += 1
    return revoked


def _refresh_error() -> AppError:
    return AppError(401, "auth.refresh_invalid", "refresh is not valid")


def _refresh_ttl() -> timedelta:
    return timedelta(seconds=settings.refresh_token_ttl_seconds)
