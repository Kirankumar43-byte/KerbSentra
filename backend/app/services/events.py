from __future__ import annotations

import base64
import binascii
import uuid
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import and_, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import AppError
from app.models import EventSource, NormalizedEvent, RawEvent
from app.schemas.events import (
    EventDetailView,
    EventListResponse,
    NormalizedEventView,
    RawEventReference,
    RawEventView,
)


async def list_events(
    session: AsyncSession,
    *,
    limit: int,
    cursor: str | None,
    start: datetime | None,
    end: datetime | None,
    source_type: str | None,
    source_name: str | None,
    event_code: str | None,
    outcome: str | None,
    data_class: str | None,
    identity_name: str | None,
    asset_name: str | None,
    source_ip: str | None,
) -> EventListResponse:
    query = (
        select(NormalizedEvent, EventSource.name, EventSource.source_type)
        .join(EventSource, EventSource.id == NormalizedEvent.event_source_id)
        .order_by(NormalizedEvent.occurred_at.desc(), NormalizedEvent.id.desc())
    )

    if start is not None:
        query = query.where(NormalizedEvent.occurred_at >= start)
    if end is not None:
        query = query.where(NormalizedEvent.occurred_at <= end)
    if source_type is not None:
        query = query.where(EventSource.source_type == source_type)
    if source_name is not None:
        query = query.where(EventSource.name == source_name)
    if event_code is not None:
        query = query.where(NormalizedEvent.event_code == event_code)
    if outcome is not None:
        query = query.where(NormalizedEvent.outcome == outcome)
    if data_class is not None:
        query = query.where(NormalizedEvent.data_class == data_class)
    if identity_name is not None:
        query = query.where(NormalizedEvent.identity_name.ilike(f"%{identity_name}%"))
    if asset_name is not None:
        query = query.where(NormalizedEvent.asset_name.ilike(f"%{asset_name}%"))
    if source_ip is not None:
        query = query.where(NormalizedEvent.source_ip == source_ip)

    if cursor is not None:
        cursor_at, cursor_id = _decode_cursor(cursor)
        query = query.where(
            or_(
                NormalizedEvent.occurred_at < cursor_at,
                and_(
                    NormalizedEvent.occurred_at == cursor_at,
                    NormalizedEvent.id < cursor_id,
                ),
            )
        )

    result = await session.execute(query.limit(limit + 1))
    rows = list(result.all())
    items = [_event_view(event, name, source) for event, name, source in rows[:limit]]
    next_cursor = _encode_cursor(rows[limit - 1][0]) if len(rows) > limit else None
    return EventListResponse(items=items, next_cursor=next_cursor)


async def get_event_detail(session: AsyncSession, event_id: uuid.UUID) -> EventDetailView:
    result = await session.execute(
        select(NormalizedEvent, EventSource.name, EventSource.source_type)
        .join(EventSource, EventSource.id == NormalizedEvent.event_source_id)
        .where(NormalizedEvent.id == event_id)
    )
    row = result.one_or_none()
    if row is None:
        raise AppError(404, "event_not_found", "normalized event not found")
    event, source_name, source_type = row
    raw = await session.get(RawEvent, event.raw_event_id)
    if raw is None:
        raise AppError(404, "event_not_found", "raw event reference not found")
    return EventDetailView(
        event=_event_view(event, source_name, source_type),
        raw_event=RawEventReference.model_validate(
            {
                "id": raw.id,
                "event_source_id": raw.event_source_id,
                "parse_status": raw.parse_status,
                "payload_sha256": raw.payload_sha256,
                "received_at": raw.received_at,
                "source_timestamp": raw.source_timestamp,
            }
        ),
    )


async def get_raw_event(session: AsyncSession, event_id: uuid.UUID) -> RawEventView:
    result = await session.execute(
        select(RawEvent)
        .join(NormalizedEvent, NormalizedEvent.raw_event_id == RawEvent.id)
        .where(NormalizedEvent.id == event_id)
    )
    raw = result.scalar_one_or_none()
    if raw is None:
        raise AppError(404, "event_not_found", "normalized event not found")
    return RawEventView.model_validate(raw)


def _event_view(
    event: NormalizedEvent,
    source_name: str,
    source_type: str,
) -> NormalizedEventView:
    values: dict[str, Any] = {
        "id": event.id,
        "raw_event_id": event.raw_event_id,
        "event_source_id": event.event_source_id,
        "source_name": source_name,
        "source_type": source_type,
        "data_class": event.data_class,
        "occurred_at": event.occurred_at,
        "ingested_at": event.ingested_at,
        "clock_skew_seconds": event.clock_skew_seconds,
        "provider": event.provider,
        "event_code": event.event_code,
        "action": event.action,
        "outcome": event.outcome,
        "identity_name": event.identity_name,
        "target_identity_name": event.target_identity_name,
        "asset_name": event.asset_name,
        "source_ip": str(event.source_ip) if event.source_ip is not None else None,
        "session_ref": event.session_ref,
        "mitre_technique": event.mitre_technique,
        "attributes": event.attributes,
    }
    return NormalizedEventView.model_validate(values)


def _encode_cursor(event: NormalizedEvent) -> str:
    raw = f"{event.occurred_at.isoformat()}|{event.id}"
    return base64.urlsafe_b64encode(raw.encode("utf-8")).decode("ascii")


def _decode_cursor(cursor: str) -> tuple[datetime, uuid.UUID]:
    try:
        raw = base64.urlsafe_b64decode(cursor.encode("ascii")).decode("utf-8")
        timestamp, identifier = raw.rsplit("|", 1)
        parsed = datetime.fromisoformat(timestamp)
        parsed = parsed.replace(tzinfo=UTC) if parsed.tzinfo is None else parsed.astimezone(UTC)
        return parsed, uuid.UUID(identifier)
    except (ValueError, UnicodeDecodeError, binascii.Error) as exc:
        raise AppError(400, "invalid_cursor", "pagination cursor is not valid") from exc
