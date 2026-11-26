from __future__ import annotations

import uuid
from datetime import datetime
from typing import Annotated

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import Principal, require_permission
from app.core.db import get_session
from app.core.permissions import PermissionName
from app.schemas.analytics import TimelineResponse
from app.services.analytics import build_timeline_response

router = APIRouter(prefix="/timeline", tags=["timeline"])


@router.get("", response_model=TimelineResponse)
async def timeline_route(
    _principal: Annotated[Principal, Depends(require_permission(PermissionName.EVENTS_READ.value))],
    session: Annotated[AsyncSession, Depends(get_session)],
    limit: Annotated[int, Query(ge=1, le=200)] = 100,
    cursor: str | None = None,
    identity_id: uuid.UUID | None = None,
    asset_id: uuid.UUID | None = None,
    start: datetime | None = None,
    end: datetime | None = None,
    display_timezone: Annotated[str, Query(max_length=64)] = "UTC",
    severity: Annotated[str | None, Query(pattern="^(low|medium|high|critical)$")] = None,
    search: Annotated[str | None, Query(max_length=128)] = None,
) -> TimelineResponse:
    return await build_timeline_response(
        session,
        identity_id=identity_id,
        asset_id=asset_id,
        start=start,
        end=end,
        limit=limit,
        cursor=cursor,
        display_timezone=display_timezone,
        severity=severity,
        search=search,
    )
