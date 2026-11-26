from __future__ import annotations

import hashlib
import hmac
from datetime import UTC, datetime
from typing import Any

from pydantic import ValidationError
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.errors import AppError
from app.core.rate_limit import get_rate_limiter
from app.core.time import utc_now
from app.models import EventSource, NormalizedEvent, RawEvent
from app.schemas.ingestion import (
    IngestionBatchRequest,
    IngestionBatchResponse,
    IngestionResultItem,
)
from app.services.audit import write_audit
from app.services.entities import observe_from_event
from app.services.lab import require_lab_authorization
from app.services.normalization import (
    canonical_json_bytes,
    fallback_event_id,
    normalize_envelope,
    validate_envelope,
)
from app.services.telemetry import record_health

settings = get_settings()


def verify_collector_token(token: str | None) -> None:
    expected = settings.ingestion_shared_secret.get_secret_value()
    if not token or not expected:
        raise AppError(
            401,
            "collector.unauthorized",
            "collector authentication is required",
            headers={"WWW-Authenticate": "Collector"},
        )
    presented_digest = hashlib.sha256(token.encode("utf-8")).digest()
    expected_digest = hashlib.sha256(expected.encode("utf-8")).digest()
    if not hmac.compare_digest(presented_digest, expected_digest):
        raise AppError(
            401,
            "collector.unauthorized",
            "collector authentication is required",
            headers={"WWW-Authenticate": "Collector"},
        )


async def enforce_ingestion_rate_limit(source_name: str, client_ip: str) -> None:
    limiter = get_rate_limiter()
    window = settings.ingestion_rate_limit_window_seconds
    checks = (
        await limiter.allow(
            f"ingestion:source:{source_name}", settings.ingestion_rate_limit_attempts, window
        ),
        await limiter.allow(
            f"ingestion:ip:{client_ip}", settings.ingestion_rate_limit_attempts, window
        ),
    )
    if not all(checks):
        raise AppError(
            429,
            "ingestion.rate_limited",
            "too many ingestion requests",
            headers={"Retry-After": str(window)},
        )


async def ingest_batch(
    session: AsyncSession,
    request: IngestionBatchRequest,
    *,
    batch_key: str | None,
    client_ip: str,
) -> IngestionBatchResponse:
    if len(request.events) > settings.ingestion_max_batch_events:
        raise AppError(
            413,
            "ingestion.batch_too_large",
            f"batch may contain at most {settings.ingestion_max_batch_events} events",
        )

    await enforce_ingestion_rate_limit(request.source_name, client_ip)
    await require_lab_authorization(
        session,
        data_class=request.data_class,
        source_type=request.source_type,
        source_name=request.source_name,
    )
    source = await _get_or_create_source(session, request)
    server_time = utc_now()
    items: list[IngestionResultItem] = []
    counts = {"accepted": 0, "duplicate": 0, "malformed": 0}
    last_event_at: datetime | None = None
    max_clock_skew = 0.0

    for raw_event in request.events:
        encoded = canonical_json_bytes(raw_event)
        payload_sha256 = hashlib.sha256(encoded).hexdigest()
        event_id = fallback_event_id(raw_event)

        if len(encoded) > settings.ingestion_max_event_bytes:
            items.append(
                await _store_malformed(
                    session,
                    source=source,
                    request=request,
                    raw_event=raw_event,
                    event_id=event_id,
                    payload_sha256=payload_sha256,
                    batch_key=batch_key,
                    source_timestamp=None,
                    detail="event payload exceeds the configured size limit",
                    counts=counts,
                )
            )
            continue

        try:
            envelope = validate_envelope(raw_event)
        except ValidationError:
            items.append(
                await _store_malformed(
                    session,
                    source=source,
                    request=request,
                    raw_event=raw_event,
                    event_id=event_id,
                    payload_sha256=payload_sha256,
                    batch_key=batch_key,
                    source_timestamp=None,
                    detail="event envelope validation failed",
                    counts=counts,
                )
            )
            continue

        idempotency_key = _idempotency_key(
            batch_key, envelope.idempotency_key, payload_sha256, event_id
        )
        existing = await session.scalar(
            select(RawEvent).where(
                RawEvent.event_source_id == source.id,
                RawEvent.idempotency_key == idempotency_key,
            )
        )
        if existing is not None:
            if existing.payload_sha256 != payload_sha256:
                raise AppError(
                    409,
                    "ingestion.idempotency_conflict",
                    "idempotency key was reused with a different payload",
                )
            counts["duplicate"] += 1
            items.append(
                IngestionResultItem(
                    event_id=event_id,
                    status="duplicate",
                    raw_event_id=existing.id,
                    detail="event was already ingested",
                )
            )
            if existing.source_timestamp is not None:
                last_event_at = _later(last_event_at, existing.source_timestamp)
            continue

        timestamp = _source_timestamp(envelope.recorded_at)
        try:
            normalized = normalize_envelope(
                envelope,
                request.source_type,
                server_time,
                settings.ingestion_max_clock_skew_seconds,
            )
        except ValueError as exc:
            items.append(
                await _store_malformed(
                    session,
                    source=source,
                    request=request,
                    raw_event=raw_event,
                    event_id=event_id,
                    payload_sha256=payload_sha256,
                    batch_key=batch_key,
                    source_timestamp=timestamp,
                    detail=str(exc),
                    counts=counts,
                    idempotency_key=idempotency_key,
                )
            )
            continue

        raw = RawEvent(
            event_source_id=source.id,
            source_timestamp=normalized.occurred_at,
            payload=raw_event,
            payload_sha256=payload_sha256,
            idempotency_key=idempotency_key,
            data_class=request.data_class,
            parse_status="accepted",
        )
        session.add(raw)
        await session.flush()
        result = normalized.result
        event = NormalizedEvent(
            raw_event_id=raw.id,
            event_source_id=source.id,
            occurred_at=normalized.occurred_at,
            ingested_at=server_time,
            clock_skew_seconds=normalized.clock_skew_seconds,
            provider=result.provider,
            event_code=result.event_code,
            action=result.action,
            outcome=result.outcome,
            identity_name=result.identity_name,
            target_identity_name=result.target_identity_name,
            asset_name=result.asset_name,
            source_ip=result.source_ip,
            session_ref=result.session_ref,
            mitre_technique=result.mitre_technique,
            attributes=result.attributes,
            data_class=request.data_class,
        )
        session.add(event)
        await session.flush()
        await observe_from_event(session, event)
        counts["accepted"] += 1
        last_event_at = _later(last_event_at, normalized.occurred_at)
        max_clock_skew = max(max_clock_skew, abs(normalized.clock_skew_seconds))
        items.append(
            IngestionResultItem(
                event_id=event_id,
                status="accepted",
                raw_event_id=raw.id,
                normalized_event_id=event.id,
            )
        )

    status = "degraded" if counts["malformed"] else "active"
    lag_seconds = (
        round((server_time - last_event_at).total_seconds(), 3)
        if last_event_at is not None
        else None
    )
    await record_health(
        session,
        event_source_id=source.id,
        status=status,
        last_event_at=last_event_at,
        lag_seconds=lag_seconds,
        clock_skew_seconds=max_clock_skew or None,
        events_received=len(request.events),
        detail=dict(counts),
        checked_at=server_time,
    )
    await write_audit(
        session,
        action="ingestion.batch.accepted",
        actor_type="collector",
        source_ip=client_ip,
        target_type="event_source",
        target_id=source.id,
        context={
            "source_name": source.name,
            "source_type": request.source_type,
            "accepted": counts["accepted"],
            "duplicate": counts["duplicate"],
            "malformed": counts["malformed"],
            "batch_idempotency": bool(batch_key),
        },
    )
    await session.commit()
    return IngestionBatchResponse(
        source_id=source.id,
        source_name=source.name,
        source_type=request.source_type,
        data_class=request.data_class,
        received=len(request.events),
        accepted=counts["accepted"],
        duplicate=counts["duplicate"],
        malformed=counts["malformed"],
        items=items,
    )


async def _store_malformed(
    session: AsyncSession,
    *,
    source: EventSource,
    request: IngestionBatchRequest,
    raw_event: dict[str, Any],
    event_id: str,
    payload_sha256: str,
    batch_key: str | None,
    source_timestamp: datetime | None,
    detail: str,
    counts: dict[str, int],
    idempotency_key: str | None = None,
) -> IngestionResultItem:
    key = idempotency_key or _idempotency_key(batch_key, None, payload_sha256, event_id)
    existing = await session.scalar(
        select(RawEvent).where(
            RawEvent.event_source_id == source.id,
            RawEvent.idempotency_key == key,
        )
    )
    if existing is not None:
        if existing.payload_sha256 != payload_sha256:
            raise AppError(
                409,
                "ingestion.idempotency_conflict",
                "idempotency key was reused with a different payload",
            )
        counts["duplicate"] += 1
        return IngestionResultItem(
            event_id=event_id,
            status="duplicate",
            raw_event_id=existing.id,
            detail="malformed event was already retained",
        )

    raw = RawEvent(
        event_source_id=source.id,
        source_timestamp=source_timestamp,
        payload=raw_event,
        payload_sha256=payload_sha256,
        idempotency_key=key,
        data_class=request.data_class,
        parse_status="malformed",
    )
    session.add(raw)
    await session.flush()
    counts["malformed"] += 1
    return IngestionResultItem(
        event_id=event_id,
        status="malformed",
        raw_event_id=raw.id,
        detail=detail,
    )


async def _get_or_create_source(
    session: AsyncSession,
    request: IngestionBatchRequest,
) -> EventSource:
    result = await session.execute(
        select(EventSource).where(EventSource.name == request.source_name)
    )
    source = result.scalar_one_or_none()
    if source is None:
        source = EventSource(
            name=request.source_name,
            source_type=request.source_type,
            data_class=request.data_class,
            enabled=True,
        )
        session.add(source)
        await session.flush()
        return source
    if source.source_type != request.source_type or source.data_class != request.data_class:
        raise AppError(
            409,
            "ingestion.source_conflict",
            "source name is already registered with a different type or data class",
        )
    if not source.enabled:
        raise AppError(403, "ingestion.source_disabled", "event source is disabled")
    return source


def _idempotency_key(
    batch_key: str | None,
    event_key: str | None,
    payload_hash: str,
    event_id: str,
) -> str:
    if batch_key:
        candidate = f"{batch_key}:{event_id}"
    elif event_key:
        candidate = event_key
    else:
        candidate = payload_hash
    if len(candidate) <= 255:
        return candidate
    return hashlib.sha256(candidate.encode("utf-8")).hexdigest()


def _source_timestamp(value: datetime) -> datetime:
    if value.tzinfo is None:
        return value.replace(tzinfo=UTC)
    return value.astimezone(UTC)


def _later(current: datetime | None, candidate: datetime) -> datetime:
    if current is None or candidate > current:
        return candidate
    return current
