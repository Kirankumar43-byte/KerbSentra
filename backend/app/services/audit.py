from __future__ import annotations

import uuid
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.request_context import get_request_id
from app.models import AuditLog


async def write_audit(
    session: AsyncSession,
    *,
    action: str,
    actor_type: str = "user",
    actor_user_id: uuid.UUID | None = None,
    target_type: str | None = None,
    target_id: uuid.UUID | None = None,
    source_ip: str | None = None,
    context: dict[str, Any] | None = None,
    request_id: str | None = None,
) -> AuditLog:
    entry = AuditLog(
        action=action,
        actor_type=actor_type,
        actor_user_id=actor_user_id,
        target_type=target_type,
        target_id=target_id,
        source_ip=source_ip,
        request_id=request_id or get_request_id(),
        context=context or {},
    )
    session.add(entry)
    await session.flush()
    return entry
