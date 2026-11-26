from __future__ import annotations

import uuid
from datetime import datetime
from typing import Annotated

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import Principal, require_permission
from app.core.db import get_session
from app.core.permissions import PermissionName
from app.schemas.events import EventDetailView, EventListResponse, RawEventView
from app.services.events import get_event_detail, get_raw_event, list_events

router = APIRouter(prefix="/events", tags=["events"])


@router.get("", response_model=EventListResponse)
async def list_events_route(
    _principal: Annotated[Principal, Depends(require_permission(PermissionName.EVENTS_READ.value))],
    session: Annotated[AsyncSession, Depends(get_session)],
    limit: Annotated[int, Query(ge=1, le=200)] = 50,
    cursor: str | None = None,
    start: datetime | None = None,
    end: datetime | None = None,
    source_type: Annotated[str | None, Query(max_length=40)] = None,
    source_name: Annotated[str | None, Query(max_length=128)] = None,
    event_code: Annotated[str | None, Query(max_length=64)] = None,
    outcome: Annotated[str | None, Query(max_length=20)] = None,
    data_class: Annotated[str | None, Query(max_length=24)] = None,
    identity_name: Annotated[str | None, Query(max_length=256)] = None,
    asset_name: Annotated[str | None, Query(max_length=256)] = None,
    source_ip: Annotated[str | None, Query(max_length=45)] = None,
) -> EventListResponse:
    return await list_events(
        session,
        limit=limit,
        cursor=cursor,
        start=start,
        end=end,
        source_type=source_type,
        source_name=source_name,
        event_code=event_code,
        outcome=outcome,
        data_class=data_class,
        identity_name=identity_name,
        asset_name=asset_name,
        source_ip=source_ip,
    )


@router.get("/{event_id}", response_model=EventDetailView)
async def get_event_route(
    event_id: uuid.UUID,
    _principal: Annotated[Principal, Depends(require_permission(PermissionName.EVENTS_READ.value))],
    session: Annotated[AsyncSession, Depends(get_session)],
) -> EventDetailView:
    return await get_event_detail(session, event_id)


@router.get("/{event_id}/raw", response_model=RawEventView)
async def get_raw_event_route(
    event_id: uuid.UUID,
    _principal: Annotated[
        Principal, Depends(require_permission(PermissionName.EVENTS_RAW_READ.value))
    ],
    session: Annotated[AsyncSession, Depends(get_session)],
) -> RawEventView:
    return await get_raw_event(session, event_id)
