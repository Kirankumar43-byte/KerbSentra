from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.errors import AppError
from app.core.security import hash_password
from app.models import (
    AuditLog,
    AuthSession,
    Permission,
    Role,
    User,
    role_permissions,
    user_roles,
)
from app.schemas.admin import AuditLogView, SessionView, UserAdminView
from app.schemas.auth import UserView


def normalize_email(email: str) -> str:
    return email.strip().lower()


async def get_user_by_email(session: AsyncSession, email: str) -> User | None:
    result = await session.execute(select(User).where(User.email == normalize_email(email)))
    return result.scalar_one_or_none()


async def get_user_by_id(session: AsyncSession, user_id: uuid.UUID) -> User | None:
    result = await session.execute(select(User).where(User.id == user_id))
    return result.scalar_one_or_none()


async def get_roles_by_names(session: AsyncSession, names: list[str]) -> list[Role]:
    cleaned = sorted({name.strip() for name in names if name.strip()})
    if not cleaned:
        raise AppError(400, "validation_error", "at least one role is required")
    result = await session.execute(select(Role).where(Role.name.in_(cleaned)))
    roles = list(result.scalars().all())
    found = {role.name for role in roles}
    missing = [name for name in cleaned if name not in found]
    if missing:
        raise AppError(
            400,
            "role_unknown",
            "one or more roles do not exist",
            details=[{"role": name} for name in missing],
        )
    return roles


async def get_permission_names(session: AsyncSession, user_id: uuid.UUID) -> list[str]:
    result = await session.execute(
        select(Permission.name)
        .join(role_permissions, Permission.id == role_permissions.c.permission_id)
        .join(Role, Role.id == role_permissions.c.role_id)
        .join(user_roles, user_roles.c.role_id == Role.id)
        .where(user_roles.c.user_id == user_id)
        .distinct()
        .order_by(Permission.name)
    )
    return list(result.scalars().all())


async def build_user_view(session: AsyncSession, user: User) -> UserView:
    roles = sorted(role.name for role in user.roles)
    permissions = await get_permission_names(session, user.id)
    return UserView(
        id=user.id,
        email=user.email,
        display_name=user.display_name,
        mfa_enabled=user.mfa_enabled,
        mfa_required=user.mfa_required,
        roles=roles,
        permissions=permissions,
    )


async def build_user_admin_view(session: AsyncSession, user: User) -> UserAdminView:
    return UserAdminView(
        id=user.id,
        email=user.email,
        display_name=user.display_name,
        mfa_enabled=user.mfa_enabled,
        mfa_required=user.mfa_required,
        mfa_disabled_at=user.mfa_disabled_at,
        disabled_at=user.disabled_at,
        created_at=user.created_at,
        updated_at=user.updated_at,
        roles=sorted(role.name for role in user.roles),
    )


async def list_users(session: AsyncSession, limit: int = 50) -> list[UserAdminView]:
    result = await session.execute(
        select(User).options(selectinload(User.roles)).order_by(User.email).limit(limit)
    )
    return [await build_user_admin_view(session, user) for user in result.scalars().all()]


async def create_user(
    session: AsyncSession,
    *,
    email: str,
    display_name: str,
    password: str,
    role_names: list[str],
) -> User:
    normalized = normalize_email(email)
    existing = await session.execute(select(User.id).where(User.email == normalized))
    if existing.scalar_one_or_none() is not None:
        raise AppError(409, "user_exists", "an operator with that email already exists")

    roles = await get_roles_by_names(session, role_names)
    user = User(
        email=normalized,
        display_name=display_name.strip(),
        password_hash=hash_password(password),
    )
    user.roles = roles
    session.add(user)
    await session.flush()
    return user


async def change_user_roles(
    session: AsyncSession,
    user: User,
    role_names: list[str],
) -> tuple[list[str], list[str]]:
    roles = await get_roles_by_names(session, role_names)
    before = sorted(role.name for role in user.roles)
    user.roles = roles
    await session.flush()
    after = sorted(role.name for role in roles)
    return before, after


async def revoke_session_family(
    session: AsyncSession,
    *,
    family_id: uuid.UUID,
    revoked_at: datetime,
) -> int:
    result = await session.execute(
        select(AuthSession).where(
            AuthSession.family_id == family_id,
            AuthSession.revoked_at.is_(None),
        )
    )
    rows = list(result.scalars().all())
    for row in rows:
        row.revoked_at = revoked_at
    return len(rows)


async def revoke_user_sessions(
    session: AsyncSession,
    *,
    user_id: uuid.UUID,
    revoked_at: datetime,
) -> int:
    result = await session.execute(
        select(AuthSession).where(
            AuthSession.user_id == user_id,
            AuthSession.revoked_at.is_(None),
        )
    )
    rows = list(result.scalars().all())
    for row in rows:
        row.revoked_at = revoked_at
    return len(rows)


async def list_sessions(
    session: AsyncSession,
    *,
    limit: int = 100,
) -> list[SessionView]:
    result = await session.execute(
        select(AuthSession).order_by(AuthSession.created_at.desc()).limit(limit)
    )
    return [SessionView.model_validate(row) for row in result.scalars().all()]


async def get_session_by_family_id(
    session: AsyncSession,
    family_id: uuid.UUID,
) -> AuthSession | None:
    result = await session.execute(
        select(AuthSession).where(AuthSession.family_id == family_id).limit(1)
    )
    return result.scalar_one_or_none()


async def get_session_by_id(
    session: AsyncSession,
    session_id: uuid.UUID,
) -> AuthSession | None:
    result = await session.execute(select(AuthSession).where(AuthSession.id == session_id))
    return result.scalar_one_or_none()


async def list_audit_logs(
    session: AsyncSession,
    *,
    action: str | None = None,
    actor_user_id: uuid.UUID | None = None,
    limit: int = 100,
) -> list[AuditLogView]:
    query = select(AuditLog).order_by(AuditLog.created_at.desc()).limit(limit)
    if action is not None:
        query = query.where(AuditLog.action == action)
    if actor_user_id is not None:
        query = query.where(AuditLog.actor_user_id == actor_user_id)
    result = await session.execute(query)
    return [AuditLogView.model_validate(row) for row in result.scalars().all()]
