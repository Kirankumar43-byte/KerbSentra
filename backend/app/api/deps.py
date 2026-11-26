from __future__ import annotations

from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from typing import Annotated, NoReturn

from fastapi import Depends, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.authorization import (
    AUTHZ_DENIED,
    FUNCTION_DENIED,
    record_authorization_audit,
)
from app.core.config import get_settings
from app.core.db import get_session
from app.core.errors import AppError
from app.core.security import decode_access_token
from app.core.time import utc_now
from app.models import AuthSession, User
from app.services.users import (
    get_permission_names,
    get_session_by_id,
    get_user_by_id,
)

settings = get_settings()
bearer_scheme = HTTPBearer(auto_error=False)


@dataclass(frozen=True)
class Principal:
    user: User
    auth_session: AuthSession
    permissions: frozenset[str]


def client_ip(request: Request) -> str:
    if settings.trust_proxy_headers:
        forwarded = request.headers.get("X-Forwarded-For", "")
        candidate = forwarded.split(",")[0].strip()
        if candidate:
            return candidate[:45]
    return request.client.host if request.client is not None else "unknown"


def user_agent(request: Request) -> str | None:
    value = request.headers.get("User-Agent", "").strip()
    if not value:
        return None
    return value[: settings.session_user_agent_max_length]


async def _deny_unauthenticated(
    request: Request,
    session: AsyncSession,
    reason: str,
) -> NoReturn:
    await record_authorization_audit(
        session,
        action=AUTHZ_DENIED,
        actor_type="anonymous",
        source_ip=client_ip(request),
        context={"path": request.url.path, "reason": reason},
    )
    raise AppError(
        401,
        "auth.token_invalid",
        "authentication is required",
        headers={"WWW-Authenticate": "Bearer"},
    )


async def get_current_principal(
    request: Request,
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer_scheme)],
    session: Annotated[AsyncSession, Depends(get_session)],
) -> Principal:
    if credentials is None or credentials.scheme.lower() != "bearer":
        await _deny_unauthenticated(request, session, "missing_credentials")

    try:
        user_id, session_id = decode_access_token(credentials.credentials)
    except AppError:
        await _deny_unauthenticated(request, session, "invalid_token")

    auth_session = await get_session_by_id(session, session_id)
    now = utc_now()
    if (
        auth_session is None
        or auth_session.user_id != user_id
        or auth_session.revoked_at is not None
        or auth_session.expires_at <= now
    ):
        await _deny_unauthenticated(request, session, "invalid_session")

    user = await get_user_by_id(session, user_id)
    if user is None or user.disabled_at is not None:
        await _deny_unauthenticated(request, session, "invalid_session")

    permissions = frozenset(await get_permission_names(session, user.id))
    return Principal(user=user, auth_session=auth_session, permissions=permissions)


def _audited_permission(
    permission: str,
    audit_action: str,
) -> Callable[..., Awaitable[Principal]]:
    async def dependency(
        request: Request,
        principal: Annotated[Principal, Depends(get_current_principal)],
        session: Annotated[AsyncSession, Depends(get_session)],
    ) -> Principal:
        if permission not in principal.permissions:
            await record_authorization_audit(
                session,
                action=audit_action,
                actor_user_id=principal.user.id,
                source_ip=client_ip(request),
                context={
                    "permission": permission,
                    "path": request.url.path,
                    "resource_type": "permission",
                    "reason": "permission_denied",
                },
            )
            raise AppError(403, FUNCTION_DENIED, "permission denied")
        return principal

    return dependency


def require_permission(permission: str) -> Callable[..., Awaitable[Principal]]:
    return _audited_permission(permission, FUNCTION_DENIED)


def require_audited_permission(
    permission: str,
    action: str,
) -> Callable[..., Awaitable[Principal]]:
    return _audited_permission(permission, action)


__all__ = [
    "Principal",
    "client_ip",
    "get_current_principal",
    "require_audited_permission",
    "require_permission",
    "user_agent",
]
