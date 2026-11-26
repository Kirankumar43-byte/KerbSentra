from __future__ import annotations

import contextlib
import inspect
import uuid
from collections.abc import Awaitable, Callable
from typing import Any, cast

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import AppError
from app.services.audit import write_audit

AUTHZ_DENIED = "authz.denied"
FUNCTION_DENIED = "authz.function_denied"
OBJECT_DENIED = "authz.object_denied"
NOT_FOUND = "authz.not_found"


async def record_authorization_audit(
    session: AsyncSession,
    *,
    action: str,
    actor_type: str = "user",
    actor_user_id: uuid.UUID | None = None,
    source_ip: str | None = None,
    context: dict[str, Any],
) -> None:
    serializable_context = {
        key: str(value) if isinstance(value, uuid.UUID) else value for key, value in context.items()
    }
    try:
        await write_audit(
            session,
            action=action,
            actor_type=actor_type,
            actor_user_id=actor_user_id,
            target_type=serializable_context.get("resource_type"),
            target_id=(
                uuid.UUID(str(serializable_context["resource_id"]))
                if isinstance(context.get("resource_id"), uuid.UUID)
                else None
            ),
            source_ip=source_ip,
            context=serializable_context,
        )
        await session.commit()
    except Exception:
        with contextlib.suppress(Exception):
            await session.rollback()


def _actor_id(actor: Any) -> uuid.UUID | None:
    user = getattr(actor, "user", None)
    identifier = getattr(user, "id", None)
    return identifier if isinstance(identifier, uuid.UUID) else None


async def authorize_object[ResourceT](
    session: AsyncSession,
    *,
    actor: Any,
    permission: str,
    resource_type: str,
    resource_id: uuid.UUID | str | None,
    load: Callable[[], Awaitable[ResourceT | None]],
    relationship: Callable[[ResourceT, Any], bool | Awaitable[bool]] | None = None,
    source_ip: str | None = None,
    path: str | None = None,
    audit_action: str = OBJECT_DENIED,
) -> ResourceT:
    permissions = cast(frozenset[str] | set[str], getattr(actor, "permissions", frozenset[str]()))
    context: dict[str, Any] = {
        "permission": permission,
        "resource_type": resource_type,
        "resource_id": str(resource_id) if resource_id is not None else None,
        "path": path or "unknown",
    }

    if permission not in permissions:
        await record_authorization_audit(
            session,
            action=audit_action,
            actor_user_id=_actor_id(actor),
            source_ip=source_ip,
            context={**context, "reason": "permission_denied"},
        )
        raise AppError(403, OBJECT_DENIED, "resource access is not permitted")

    resource = await load()
    if resource is None:
        await record_authorization_audit(
            session,
            action=NOT_FOUND,
            actor_user_id=_actor_id(actor),
            source_ip=source_ip,
            context={**context, "reason": "resource_not_found"},
        )
        raise AppError(404, NOT_FOUND, "resource was not found")

    if relationship is not None:
        allowed = relationship(resource, actor)
        if inspect.isawaitable(allowed):
            allowed = await allowed
        if not allowed:
            await record_authorization_audit(
                session,
                action=audit_action,
                actor_user_id=_actor_id(actor),
                source_ip=source_ip,
                context={**context, "reason": "relationship_denied"},
            )
            raise AppError(403, OBJECT_DENIED, "resource access is not permitted")
    return resource


__all__ = [
    "AUTHZ_DENIED",
    "FUNCTION_DENIED",
    "NOT_FOUND",
    "OBJECT_DENIED",
    "authorize_object",
    "record_authorization_audit",
]
