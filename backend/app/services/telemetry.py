from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import and_, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.time import utc_now
from app.models import EventSource, TelemetryHealth
from app.schemas.telemetry import (
    TelemetryGapsResponse,
    TelemetryGapView,
    TelemetryHealthResponse,
    TelemetrySearchView,
    TelemetrySourceHealthView,
)

settings = get_settings()

_SOURCE_TYPES = ("windows_event_log", "sysmon", "wazuh")
_STALE_AFTER_SECONDS = settings.telemetry_stale_after_seconds

_SEARCH_LIMITATIONS = (
    "OpenSearch is not deployed in this build; search is served from PostgreSQL.",
    "Telemetry health is derived from accepted intake records and does not prove agent liveness.",
    "Fixture telemetry is labeled synthetic_fixture and does not represent a connected lab.",
)


async def record_health(
    session: AsyncSession,
    *,
    event_source_id: uuid.UUID,
    status: str,
    last_event_at: datetime | None,
    lag_seconds: float | None,
    clock_skew_seconds: float | None,
    events_received: int,
    detail: dict[str, Any],
    checked_at: datetime,
) -> TelemetryHealth:
    entry = TelemetryHealth(
        event_source_id=event_source_id,
        status=status,
        last_event_at=last_event_at,
        lag_seconds=lag_seconds,
        clock_skew_seconds=clock_skew_seconds,
        events_received=events_received,
        detail=detail,
        checked_at=checked_at,
    )
    session.add(entry)
    await session.flush()
    return entry


async def list_latest_health(
    session: AsyncSession,
) -> list[tuple[TelemetryHealth, EventSource]]:
    latest = (
        select(
            TelemetryHealth.event_source_id,
            func.max(TelemetryHealth.checked_at).label("checked_at"),
        )
        .group_by(TelemetryHealth.event_source_id)
        .subquery()
    )
    result = await session.execute(
        select(TelemetryHealth, EventSource)
        .join(
            latest,
            and_(
                TelemetryHealth.event_source_id == latest.c.event_source_id,
                TelemetryHealth.checked_at == latest.c.checked_at,
            ),
        )
        .join(EventSource, EventSource.id == TelemetryHealth.event_source_id)
        .order_by(EventSource.name)
    )
    return [(row[0], row[1]) for row in result.all()]


async def build_health_response(session: AsyncSession) -> TelemetryHealthResponse:
    rows = await list_latest_health(session)
    sources = [
        TelemetrySourceHealthView.model_validate(
            {
                "id": health.id,
                "event_source_id": source.id,
                "source_name": source.name,
                "source_type": source.source_type,
                "data_class": source.data_class,
                "checked_at": health.checked_at,
                "status": health.status,
                "last_event_at": health.last_event_at,
                "lag_seconds": health.lag_seconds,
                "clock_skew_seconds": health.clock_skew_seconds,
                "events_received": health.events_received,
                "detail": health.detail,
            }
        )
        for health, source in rows
    ]
    return TelemetryHealthResponse(
        sources=sources,
        search=TelemetrySearchView.model_validate(
            {
                "status": "disabled",
                "detail": (
                    "Phase 4 event search is served from PostgreSQL; "
                    "no OpenSearch index is configured."
                ),
            }
        ),
        limitations=list(_SEARCH_LIMITATIONS),
    )


async def build_gaps_response(session: AsyncSession) -> TelemetryGapsResponse:
    rows = await list_latest_health(session)
    now = utc_now()
    gap_values: list[dict[str, Any]] = []

    for health, source in rows:
        if health.status == "no_data":
            gap_values.append(
                {
                    "gap_type": "no_data",
                    "source_name": source.name,
                    "source_type": source.source_type,
                    "detail": "The source is registered but has no accepted event intake.",
                    "observed_at": health.checked_at,
                }
            )
        elif health.status == "degraded":
            gap_values.append(
                {
                    "gap_type": "degraded",
                    "source_name": source.name,
                    "source_type": source.source_type,
                    "detail": "The latest batch contained malformed or duplicate events.",
                    "observed_at": health.checked_at,
                }
            )
        elif health.last_event_at is not None:
            lag = (now - health.last_event_at).total_seconds()
            if lag > _STALE_AFTER_SECONDS:
                gap_values.append(
                    {
                        "gap_type": "stale",
                        "source_name": source.name,
                        "source_type": source.source_type,
                        "detail": f"No accepted event has arrived for {int(lag)} seconds.",
                        "observed_at": health.checked_at,
                    }
                )

    configured = {source.source_type for _, source in rows}
    for source_type in _SOURCE_TYPES:
        if source_type not in configured:
            gap_values.append(
                {
                    "gap_type": "no_source_configured",
                    "source_name": None,
                    "source_type": source_type,
                    "detail": "No source of this type has submitted an authenticated batch.",
                    "observed_at": None,
                }
            )

    return TelemetryGapsResponse(
        gaps=[TelemetryGapView.model_validate(item) for item in gap_values],
        limitations=[
            *list(_SEARCH_LIMITATIONS),
            (
                "Coverage is evaluated by the Phase 5 detection engine; "
                "missing required telemetry produces not_evaluable results."
            ),
            (
                f"Stale intake is reported after {_STALE_AFTER_SECONDS} seconds "
                "without an accepted event."
            ),
        ],
    )
