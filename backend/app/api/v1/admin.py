from __future__ import annotations

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Query, Request
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import Principal, client_ip, require_permission
from app.core.authorization import OBJECT_DENIED
from app.core.config import get_settings
from app.core.db import get_session
from app.core.errors import AppError
from app.core.permissions import PermissionName
from app.core.time import utc_now
from app.schemas.admin import (
    AuditLogView,
    SessionView,
    UserAdminView,
    UserCreateRequest,
    UserUpdateRequest,
)
from app.schemas.mfa import AdminMfaResetRequest, AdminMfaResetResponse
from app.services.audit import write_audit
from app.services.mfa import reset_for_admin
from app.services.users import (
    build_user_admin_view,
    change_user_roles,
    create_user,
    get_session_by_id,
    get_user_by_id,
    list_audit_logs,
    list_sessions,
    list_users,
    revoke_session_family,
    revoke_user_sessions,
)

settings = get_settings()
router = APIRouter(prefix="/admin", tags=["administration"])


@router.get("/users", response_model=list[UserAdminView])
async def list_users_route(
    _principal: Annotated[Principal, Depends(require_permission(PermissionName.USERS_READ.value))],
    session: Annotated[AsyncSession, Depends(get_session)],
    limit: Annotated[int, Query(ge=1, le=200)] = 50,
) -> list[UserAdminView]:
    return await list_users(session, limit=limit)


@router.post("/users", response_model=UserAdminView, status_code=201)
async def create_user_route(
    payload: UserCreateRequest,
    request: Request,
    principal: Annotated[Principal, Depends(require_permission(PermissionName.USERS_WRITE.value))],
    session: Annotated[AsyncSession, Depends(get_session)],
) -> UserAdminView:
    raw_password = payload.password.get_secret_value()
    if not settings.password_min_length <= len(raw_password) <= settings.password_max_length:
        raise AppError(
            400, "password_policy", "password does not meet the configured length policy"
        )
    user = await create_user(
        session,
        email=str(payload.email),
        display_name=payload.display_name,
        password=raw_password,
        role_names=payload.roles,
    )
    await write_audit(
        session,
        action="user.created",
        actor_user_id=principal.user.id,
        source_ip=client_ip(request),
        target_type="user",
        target_id=user.id,
        context={"email": user.email, "roles": sorted(payload.roles)},
    )
    view = await build_user_admin_view(session, user)
    await session.commit()
    return view


@router.patch("/users/{user_id}", response_model=UserAdminView)
async def update_user_route(
    user_id: uuid.UUID,
    payload: UserUpdateRequest,
    request: Request,
    principal: Annotated[Principal, Depends(require_permission(PermissionName.USERS_WRITE.value))],
    session: Annotated[AsyncSession, Depends(get_session)],
) -> UserAdminView:
    target = await get_user_by_id(session, user_id)
    if target is None:
        raise AppError(404, "user_not_found", "operator not found")

    now = utc_now()
    changes: dict[str, object] = {}
    revoked_sessions = 0

    if payload.roles is not None:
        if target.id == principal.user.id:
            raise AppError(409, "self_role_change", "you cannot change your own roles")
        before, after = await change_user_roles(session, target, payload.roles)
        if before != after:
            changes["roles_before"] = before
            changes["roles_after"] = after
            await write_audit(
                session,
                action="user.roles_changed",
                actor_user_id=principal.user.id,
                source_ip=client_ip(request),
                target_type="user",
                target_id=target.id,
                context={"roles_before": before, "roles_after": after},
            )

    if payload.display_name is not None and payload.display_name != target.display_name:
        changes["display_name"] = payload.display_name
        target.display_name = payload.display_name
        await write_audit(
            session,
            action="user.updated",
            actor_user_id=principal.user.id,
            source_ip=client_ip(request),
            target_type="user",
            target_id=target.id,
            context={"display_name": payload.display_name},
        )

    if payload.disabled is not None:
        if payload.disabled and target.id == principal.user.id:
            raise AppError(409, "self_disable", "you cannot disable your own operator account")
        currently_disabled = target.disabled_at is not None
        if payload.disabled and not currently_disabled:
            target.disabled_at = now
            revoked_sessions = await revoke_user_sessions(
                session, user_id=target.id, revoked_at=now
            )
            await write_audit(
                session,
                action="user.status_changed",
                actor_user_id=principal.user.id,
                source_ip=client_ip(request),
                target_type="user",
                target_id=target.id,
                context={"disabled": True, "revoked_sessions": revoked_sessions},
            )
        elif not payload.disabled and currently_disabled:
            target.disabled_at = None
            await write_audit(
                session,
                action="user.status_changed",
                actor_user_id=principal.user.id,
                source_ip=client_ip(request),
                target_type="user",
                target_id=target.id,
                context={"disabled": False},
            )

    if not changes and payload.disabled is None and payload.display_name is None:
        raise AppError(400, "no_changes", "no changes were applied")

    target.updated_at = now
    view = await build_user_admin_view(session, target)
    await session.commit()
    return view


@router.post("/users/{user_id}/mfa/reset", response_model=AdminMfaResetResponse)
async def reset_user_mfa_route(
    user_id: uuid.UUID,
    payload: AdminMfaResetRequest,
    request: Request,
    principal: Annotated[Principal, Depends(require_permission(PermissionName.USERS_WRITE.value))],
    session: Annotated[AsyncSession, Depends(get_session)],
) -> AdminMfaResetResponse:
    target = await get_user_by_id(session, user_id)
    if target is None:
        raise AppError(404, OBJECT_DENIED, "operator not found")
    return await reset_for_admin(
        session,
        actor=principal.user,
        target=target,
        require_mfa=payload.require_mfa,
        source_ip=client_ip(request),
    )


@router.get("/sessions", response_model=list[SessionView])
async def list_sessions_route(
    _principal: Annotated[
        Principal, Depends(require_permission(PermissionName.SESSIONS_READ.value))
    ],
    session: Annotated[AsyncSession, Depends(get_session)],
    limit: Annotated[int, Query(ge=1, le=500)] = 100,
) -> list[SessionView]:
    return await list_sessions(session, limit=limit)


@router.post("/sessions/{session_id}/revoke", response_model=SessionView)
async def revoke_session_route(
    session_id: uuid.UUID,
    request: Request,
    principal: Annotated[
        Principal, Depends(require_permission(PermissionName.SESSIONS_REVOKE.value))
    ],
    session: Annotated[AsyncSession, Depends(get_session)],
) -> SessionView:
    target_session = await get_session_by_id(session, session_id)
    if target_session is None:
        raise AppError(404, "session_not_found", "session not found")
    now = utc_now()
    revoked = await revoke_session_family(
        session,
        family_id=target_session.family_id,
        revoked_at=now,
    )
    await write_audit(
        session,
        action="session.revoked",
        actor_user_id=principal.user.id,
        source_ip=client_ip(request),
        target_type="session_family",
        target_id=target_session.family_id,
        context={"session_id": str(session_id), "revoked_sessions": revoked},
    )
    await session.commit()
    return SessionView.model_validate(target_session)


@router.get("/audit", response_model=list[AuditLogView])
async def list_audit_route(
    _principal: Annotated[Principal, Depends(require_permission(PermissionName.AUDIT_READ.value))],
    session: Annotated[AsyncSession, Depends(get_session)],
    action: Annotated[str | None, Query(max_length=100)] = None,
    actor_user_id: uuid.UUID | None = None,
    limit: Annotated[int, Query(ge=1, le=500)] = 100,
) -> list[AuditLogView]:
    return await list_audit_logs(
        session,
        action=action,
        actor_user_id=actor_user_id,
        limit=limit,
    )
