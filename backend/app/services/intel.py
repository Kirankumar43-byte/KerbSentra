from __future__ import annotations

import uuid
from typing import Any, Literal, cast

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.rate_limit import enforce_intel_rate_limit
from app.core.time import utc_now
from app.integrations.intel import IntelQuery, build_provider
from app.models import ThreatEnrichment, ThreatIndicator
from app.schemas.intel import (
    IntelEnrichmentView,
    IntelEnrichRequest,
    IntelEnrichResponse,
    IntelIndicatorDetailResponse,
    IntelIndicatorListResponse,
    IntelIndicatorView,
    IntelStatusResponse,
)
from app.services.audit import write_audit

settings = get_settings()

_BASE_LIMITATIONS = [
    "Threat intelligence output is untrusted attribution data and never changes detections.",
    "Provider responses are validated, bounded, and never returned verbatim.",
]


def _indicator_view(row: ThreatIndicator) -> IntelIndicatorView:
    return IntelIndicatorView(
        id=row.id,
        indicator_type=cast(Literal["ip", "domain", "sha256"], row.indicator_type),
        value=row.value,
        first_seen_at=row.first_seen_at,
        data_class=cast(Literal["lab_live", "synthetic_fixture", "demo"], row.data_class),
    )


def _enrichment_view(row: ThreatEnrichment) -> IntelEnrichmentView:
    raw = dict(row.raw)
    return IntelEnrichmentView(
        id=row.id,
        indicator_id=row.indicator_id,
        provider=cast(Literal["fixture", "http"], row.provider),
        provider_ref=row.provider_ref,
        fetched_at=row.fetched_at,
        expires_at=row.expires_at,
        confidence=row.confidence,
        attribution=row.attribution,
        reputation=str(raw.get("reputation")) if raw.get("reputation") is not None else None,
        status=cast(Any, row.status),
    )


async def intel_status() -> IntelStatusResponse:
    provider = settings.threat_intel_provider
    limitations = list(_BASE_LIMITATIONS)
    if provider == "":
        limitations.append("No threat intelligence provider is configured.")
    elif provider == "fixture":
        limitations.append("Fixture provider returns synthetic data only.")
    else:
        limitations.append("Provider redirects are not followed and responses are size-bounded.")
    return IntelStatusResponse(
        provider=provider,
        configured=provider != "",
        provider_state="not_configured" if provider == "" else provider,
        cache_ttl_seconds=settings.threat_intel_cache_ttl_seconds,
        max_indicators=settings.threat_intel_max_indicators,
        limitations=limitations,
    )


async def list_indicators(
    session: AsyncSession, *, limit: int, cursor: str | None
) -> IntelIndicatorListResponse:
    try:
        offset = int(cursor or "0")
    except ValueError:
        offset = 0
    if offset < 0:
        offset = 0
    rows = list(
        (
            await session.execute(
                select(ThreatIndicator)
                .order_by(ThreatIndicator.first_seen_at.desc())
                .offset(offset)
            )
        ).scalars()
    )
    page = rows[:limit]
    return IntelIndicatorListResponse(
        items=[_indicator_view(row) for row in page],
        next_cursor=str(offset + limit) if len(rows) > limit else None,
        limitations=list(_BASE_LIMITATIONS),
    )


async def get_indicator(
    session: AsyncSession, indicator_id: uuid.UUID
) -> IntelIndicatorDetailResponse:
    indicator = await session.get(ThreatIndicator, indicator_id)
    if indicator is None:
        from app.core.errors import AppError

        raise AppError(404, "intel.indicator_not_found", "indicator was not found")
    enrichments = list(
        (
            await session.execute(
                select(ThreatEnrichment)
                .where(
                    ThreatEnrichment.indicator_id == indicator_id,
                    ThreatEnrichment.expires_at > utc_now(),
                    ThreatEnrichment.status == "active",
                )
                .order_by(ThreatEnrichment.fetched_at.desc())
            )
        ).scalars()
    )
    return IntelIndicatorDetailResponse(
        indicator=_indicator_view(indicator),
        enrichments=[_enrichment_view(row) for row in enrichments],
        limitations=list(_BASE_LIMITATIONS),
    )


async def enrich_indicator(
    session: AsyncSession,
    *,
    payload: IntelEnrichRequest,
    actor_id: uuid.UUID,
    source_ip: str | None,
) -> IntelEnrichResponse:
    await enforce_intel_rate_limit(str(actor_id), "enrich")
    query = IntelQuery(indicator_type=payload.indicator_type, value=payload.value)
    provider = build_provider(settings)
    if provider is None:
        await write_audit(
            session,
            action="intel.enrich_not_configured",
            actor_user_id=actor_id,
            target_type="threat_indicator",
            source_ip=source_ip,
            context={"indicator_type": query.indicator_type},
        )
        await session.commit()
        return IntelEnrichResponse(
            status="not_configured",
            limitations=[
                "No threat intelligence provider is configured; no indicator was stored.",
                *list(_BASE_LIMITATIONS),
            ],
        )

    indicator = await session.scalar(
        select(ThreatIndicator).where(
            ThreatIndicator.indicator_type == query.indicator_type,
            ThreatIndicator.value == query.value,
        )
    )
    if indicator is not None:
        cached = await session.scalar(
            select(ThreatEnrichment)
            .where(
                ThreatEnrichment.indicator_id == indicator.id,
                ThreatEnrichment.expires_at > utc_now(),
                ThreatEnrichment.status == "active",
            )
            .order_by(ThreatEnrichment.fetched_at.desc())
        )
        if cached is not None:
            return IntelEnrichResponse(
                indicator=_indicator_view(indicator),
                enrichments=[_enrichment_view(cached)],
                status="ok",
                limitations=[
                    "Returned an unexpired cached enrichment.",
                    *list(_BASE_LIMITATIONS),
                ],
            )

    result = await provider.lookup(query)
    limitations = list(result.limitations)
    if result.status != "ok" or result.raw is None:
        await write_audit(
            session,
            action="intel.enrich_failed",
            actor_user_id=actor_id,
            target_type="threat_indicator",
            source_ip=source_ip,
            context={"indicator_type": query.indicator_type, "status": result.status},
        )
        await session.commit()
        return IntelEnrichResponse(
            status=result.status, limitations=[*limitations, *_BASE_LIMITATIONS]
        )

    if indicator is None:
        indicator = ThreatIndicator(
            indicator_type=query.indicator_type,
            value=query.value,
            data_class=str(result.raw.get("data_class", "lab_live")),
        )
        session.add(indicator)
        await session.flush()
    enrichment = ThreatEnrichment(
        indicator_id=indicator.id,
        provider=result.provider or "http",
        provider_ref=result.provider_ref,
        confidence=result.confidence,
        attribution=result.attribution,
        fetched_at=result.fetched_at or utc_now(),
        expires_at=result.expires_at or utc_now(),
        status="active",
        raw=result.raw,
    )
    session.add(enrichment)
    await write_audit(
        session,
        action="intel.enrich_succeeded",
        actor_user_id=actor_id,
        target_type="threat_indicator",
        target_id=indicator.id,
        source_ip=source_ip,
        context={
            "indicator_type": query.indicator_type,
            "provider": enrichment.provider,
            "status": "ok",
        },
    )
    await session.commit()
    return IntelEnrichResponse(
        indicator=_indicator_view(indicator),
        enrichments=[_enrichment_view(enrichment)],
        status="ok",
        limitations=[*limitations, *_BASE_LIMITATIONS],
    )
