from __future__ import annotations

import base64
import binascii
import hashlib
import json
import uuid
from datetime import UTC, datetime, timedelta
from typing import Any, Literal, cast
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from sqlalchemy import ColumnElement, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.analytics.behavior import build_behavior
from app.analytics.config import AnalyticsConfig
from app.analytics.correlation import build_correlations
from app.analytics.privilege import analyze_privilege_exposure
from app.analytics.risk import calculate_risk
from app.analytics.timeline import build_timeline
from app.core.config import get_settings
from app.core.errors import AppError
from app.core.time import utc_now
from app.models import (
    Alert,
    AlertEvidence,
    Asset,
    Correlation,
    CorrelationEvidence,
    Identity,
    IdentityAnomaly,
    IdentityBaseline,
    IdentityPrivilegeObservation,
    IdentityRiskIndicator,
    IdentityRiskSnapshot,
    NormalizedEvent,
)
from app.schemas.analytics import (
    AnalyticsOperationResult,
    AssetInvestigationView,
    BehaviorAnomalyListResponse,
    BehaviorAnomalyView,
    CorrelationEvidenceView,
    CorrelationListResponse,
    CorrelationView,
    EvidenceRef,
    GraphEdgeView,
    GraphNodeView,
    GraphResponse,
    IdentityInvestigationView,
    IdentityRiskProfileView,
    PrivilegeExposureListResponse,
    PrivilegeExposureView,
    RiskIndicatorView,
    RiskOverviewItem,
    RiskOverviewResponse,
    RiskSnapshotView,
    TimelineEntryView,
    TimelineResponse,
)
from app.services.audit import write_audit

settings = get_settings()
config = AnalyticsConfig.from_settings(settings)

_LIMITATIONS = [
    "Risk, correlation, timeline, and analytics results are derived only from stored records.",
    "No live directory, Wazuh manager, agent, or analyst action is connected in this phase.",
    "Correlations and statistical anomalies are observations, not confirmed incidents.",
]

_GRAPH_RECORD_TYPES = {"event", "alert", "identity", "asset", "privilege_observation"}


def _offset(cursor: str | None) -> int:
    if cursor is None:
        return 0
    if not cursor.isdigit():
        raise AppError(400, "analytics.invalid_cursor", "pagination cursor is not valid")
    return int(cursor)


def _next_cursor(offset: int, limit: int, row_count: int) -> str | None:
    return str(offset + limit) if row_count > limit else None


def _data_class_from_events(events: list[dict[str, Any]]) -> str:
    classes = {str(event.get("data_class", "synthetic_fixture")) for event in events}
    if "lab_live" in classes:
        return "lab_live"
    if classes == {"demo"}:
        return "demo"
    return "synthetic_fixture"


def _event_record(event: NormalizedEvent) -> dict[str, Any]:
    return {
        "id": event.id,
        "identity_id": event.identity_id,
        "target_identity_id": event.target_identity_id,
        "asset_id": event.asset_id,
        "identity_name": event.identity_name,
        "target_identity_name": event.target_identity_name,
        "asset_name": event.asset_name,
        "occurred_at": event.occurred_at,
        "provider": event.provider,
        "event_code": event.event_code,
        "action": event.action,
        "outcome": event.outcome,
        "source_ip": str(event.source_ip) if event.source_ip is not None else None,
        "mitre_technique": event.mitre_technique,
        "attributes": event.attributes,
        "clock_skew_seconds": event.clock_skew_seconds,
        "data_class": event.data_class,
    }


def _alert_record(alert: Alert, data_class: str) -> dict[str, Any]:
    return {
        "id": alert.id,
        "identity_id": alert.identity_id,
        "target_identity_id": alert.target_identity_id,
        "asset_id": alert.asset_id,
        "identity_name": alert.identity_name,
        "target_identity_name": alert.target_identity_name,
        "asset_name": alert.asset_name,
        "source_ip": str(alert.source_ip) if alert.source_ip is not None else None,
        "severity": alert.severity,
        "rule_key": alert.rule.key,
        "occurred_at": alert.occurred_at,
        "data_class": data_class,
        "evidence_event_ids": [evidence.normalized_event_id for evidence in alert.evidence],
    }


def _observation_record(observation: IdentityPrivilegeObservation) -> dict[str, Any]:
    return {
        "id": observation.id,
        "identity_id": observation.identity_id,
        "target_identity_id": observation.target_identity_id,
        "identity_name": observation.identity.normalized_name,
        "observation_type": observation.observation_type,
        "source_type": observation.source_type,
        "source_id": observation.source_id,
        "observed_at": observation.observed_at,
        "detail": observation.detail,
        "data_class": observation.data_class,
    }


async def _get_identity(session: AsyncSession, identity_id: uuid.UUID) -> Identity:
    identity = await session.get(Identity, identity_id)
    if identity is None:
        raise AppError(404, "identity_not_found", "identity not found")
    return identity


async def _get_asset(session: AsyncSession, asset_id: uuid.UUID) -> Asset:
    asset = await session.get(Asset, asset_id)
    if asset is None:
        raise AppError(404, "asset_not_found", "asset not found")
    return asset


async def _identity_names(session: AsyncSession) -> dict[str, str]:
    rows = (await session.scalars(select(Identity))).all()
    return {
        str(identity.id): identity.display_name or identity.normalized_name for identity in rows
    }


async def _asset_names(session: AsyncSession) -> dict[str, str]:
    rows = (await session.scalars(select(Asset))).all()
    return {str(asset.id): asset.hostname or asset.normalized_name for asset in rows}


def _window(start: datetime | None, end: datetime | None) -> tuple[datetime, datetime]:
    now = utc_now()
    resolved_start = start or now - timedelta(hours=config.analytics_lookback_hours)
    resolved_end = end or now
    if resolved_start >= resolved_end:
        raise AppError(400, "analytics.invalid_window", "start must be before end")
    if resolved_end - resolved_start > timedelta(hours=config.analytics_lookback_hours):
        raise AppError(
            400, "analytics.window_too_large", "time window exceeds the configured limit"
        )
    return resolved_start, resolved_end


async def _load_events(
    session: AsyncSession,
    *,
    identity: Identity | None,
    asset: Asset | None,
    start: datetime | None,
    end: datetime | None,
    limit: int,
) -> list[NormalizedEvent]:
    resolved_start, resolved_end = _window(start, end)
    query = select(NormalizedEvent).where(
        NormalizedEvent.occurred_at >= resolved_start,
        NormalizedEvent.occurred_at <= resolved_end,
    )
    if identity is not None:
        conditions = [
            NormalizedEvent.identity_id == identity.id,
            NormalizedEvent.target_identity_id == identity.id,
        ]
        if identity.normalized_name:
            conditions.extend(
                [
                    NormalizedEvent.identity_name == identity.normalized_name,
                    NormalizedEvent.target_identity_name == identity.normalized_name,
                ]
            )
        query = query.where(or_(*conditions))
    if asset is not None:
        conditions = [NormalizedEvent.asset_id == asset.id]
        if asset.normalized_name:
            conditions.append(NormalizedEvent.asset_name == asset.normalized_name)
        query = query.where(or_(*conditions))
    rows = (
        await session.scalars(
            query.order_by(NormalizedEvent.occurred_at.desc(), NormalizedEvent.id.desc()).limit(
                min(limit, config.analytics_max_events)
            )
        )
    ).all()
    return list(rows)


async def _load_alerts(
    session: AsyncSession,
    *,
    identity: Identity | None,
    asset: Asset | None,
    start: datetime | None,
    end: datetime | None,
    limit: int,
) -> list[Alert]:
    resolved_start, resolved_end = _window(start, end)
    query = (
        select(Alert)
        .distinct()
        .join(AlertEvidence, AlertEvidence.alert_id == Alert.id, isouter=True)
        .join(
            NormalizedEvent,
            NormalizedEvent.id == AlertEvidence.normalized_event_id,
            isouter=True,
        )
        .options(selectinload(Alert.rule), selectinload(Alert.evidence))
        .where(Alert.occurred_at >= resolved_start, Alert.occurred_at <= resolved_end)
    )
    if identity is not None:
        conditions = [
            Alert.identity_id == identity.id,
            Alert.target_identity_id == identity.id,
            NormalizedEvent.identity_id == identity.id,
            NormalizedEvent.target_identity_id == identity.id,
        ]
        if identity.normalized_name:
            conditions.extend(
                [
                    Alert.identity_name == identity.normalized_name,
                    Alert.target_identity_name == identity.normalized_name,
                    NormalizedEvent.identity_name == identity.normalized_name,
                    NormalizedEvent.target_identity_name == identity.normalized_name,
                ]
            )
        query = query.where(or_(*conditions))
    if asset is not None:
        conditions = [
            Alert.asset_id == asset.id,
            NormalizedEvent.asset_id == asset.id,
        ]
        if asset.normalized_name:
            conditions.extend(
                [
                    Alert.asset_name == asset.normalized_name,
                    NormalizedEvent.asset_name == asset.normalized_name,
                ]
            )
        query = query.where(or_(*conditions))
    rows = (
        await session.scalars(
            query.order_by(Alert.occurred_at.desc(), Alert.id.desc()).limit(
                min(limit, config.analytics_max_alerts)
            )
        )
    ).all()
    return list(rows)


async def _load_observations(
    session: AsyncSession,
    *,
    identity: Identity | None,
    limit: int,
) -> list[IdentityPrivilegeObservation]:
    query = select(IdentityPrivilegeObservation).options(
        selectinload(IdentityPrivilegeObservation.identity)
    )
    if identity is not None:
        query = query.where(IdentityPrivilegeObservation.identity_id == identity.id)
    rows = (
        await session.scalars(
            query.order_by(IdentityPrivilegeObservation.observed_at.desc()).limit(
                min(limit, config.analytics_max_events)
            )
        )
    ).all()
    return list(rows)


async def _load_correlations(
    session: AsyncSession,
    *,
    identity_id: uuid.UUID | None,
    target_identity_id: uuid.UUID | None,
    asset_id: uuid.UUID | None,
    basis: str | None,
    rule_id: str | None,
    start: datetime | None,
    end: datetime | None,
    limit: int,
    offset: int,
) -> list[Correlation]:
    query = select(Correlation).options(selectinload(Correlation.evidence))
    identity_filters: list[ColumnElement[bool]] = []
    if identity_id is not None:
        identity_filters.append(Correlation.identity_id == identity_id)
    if target_identity_id is not None:
        identity_filters.append(Correlation.target_identity_id == target_identity_id)
    if identity_filters:
        query = query.where(or_(*identity_filters))
    if asset_id is not None:
        query = query.where(Correlation.asset_id == asset_id)
    if basis:
        query = query.where(Correlation.basis == basis)
    if rule_id:
        query = query.where(Correlation.rule_id == rule_id)
    if start is not None:
        query = query.where(Correlation.window_end >= start)
    if end is not None:
        query = query.where(Correlation.window_start <= end)
    rows = (
        await session.scalars(
            query.order_by(Correlation.window_start.desc(), Correlation.id.desc())
            .offset(offset)
            .limit(min(limit, config.analytics_max_alerts))
        )
    ).all()
    return list(rows)


async def _load_scope(
    session: AsyncSession,
    *,
    identity_id: uuid.UUID | None = None,
    asset_id: uuid.UUID | None = None,
    start: datetime | None = None,
    end: datetime | None = None,
    event_limit: int | None = None,
    alert_limit: int | None = None,
) -> tuple[
    Identity | Asset | None, list[dict[str, Any]], list[dict[str, Any]], list[dict[str, Any]]
]:
    identity = await _get_identity(session, identity_id) if identity_id is not None else None
    asset = await _get_asset(session, asset_id) if asset_id is not None else None
    events = await _load_events(
        session,
        identity=identity if isinstance(identity, Identity) else None,
        asset=asset if isinstance(asset, Asset) else None,
        start=start,
        end=end,
        limit=event_limit or config.analytics_max_events,
    )
    alerts = await _load_alerts(
        session,
        identity=identity if isinstance(identity, Identity) else None,
        asset=asset if isinstance(asset, Asset) else None,
        start=start,
        end=end,
        limit=alert_limit or config.analytics_max_alerts,
    )
    event_records = [_event_record(event) for event in events]
    alert_records = [
        _alert_record(alert, _data_class_from_events(event_records)) for alert in alerts
    ]
    observations = await _load_observations(
        session,
        identity=identity if isinstance(identity, Identity) else None,
        limit=config.analytics_max_events,
    )
    return (
        identity or asset,
        event_records,
        alert_records,
        [_observation_record(value) for value in observations],
    )


def _indicator_views(snapshot: IdentityRiskSnapshot) -> list[RiskIndicatorView]:
    return [
        RiskIndicatorView(
            key=indicator.key,
            label=indicator.label,
            contribution=indicator.contribution,
            reason=indicator.reason,
            evidence=[EvidenceRef.model_validate(value) for value in indicator.evidence],
            observation_kind=cast(Literal["observed", "potential"], indicator.observation_kind),
        )
        for indicator in snapshot.indicators
    ]


def _snapshot_view(snapshot: IdentityRiskSnapshot) -> RiskSnapshotView:
    return RiskSnapshotView(
        id=str(snapshot.id),
        score=snapshot.score,
        category=cast(Any, snapshot.category),
        status=cast(Any, snapshot.status),
        sufficiency=cast(Any, snapshot.sufficiency),
        calculation_version=snapshot.calculation_version,
        config_hash=snapshot.config_hash,
        window_start=snapshot.window_start,
        window_end=snapshot.window_end,
        evidence_count=snapshot.evidence_count,
        calculated_at=snapshot.calculated_at,
        indicators=_indicator_views(snapshot),
    )


def _correlation_view(correlation: Correlation) -> CorrelationView:
    return CorrelationView(
        id=str(correlation.id),
        rule_id=correlation.rule_id,
        rule_version=correlation.rule_version,
        basis=cast(Any, correlation.basis),
        strength=cast(Any, correlation.strength),
        identity_id=str(correlation.identity_id) if correlation.identity_id else None,
        target_identity_id=(
            str(correlation.target_identity_id) if correlation.target_identity_id else None
        ),
        asset_id=str(correlation.asset_id) if correlation.asset_id else None,
        window_start=correlation.window_start,
        window_end=correlation.window_end,
        identifiers=dict(correlation.identifiers),
        summary=correlation.summary,
        evidence_count=correlation.evidence_count,
        data_class=cast(Any, correlation.data_class),
        created_at=correlation.created_at,
        evidence=[
            CorrelationEvidenceView(
                record_type=item.record_type,
                record_id=str(item.record_id),
                role=item.role,
                summary=dict(item.summary),
            )
            for item in correlation.evidence
        ],
    )


async def _identity_snapshots(
    session: AsyncSession, identity_id: uuid.UUID
) -> list[IdentityRiskSnapshot]:
    query = (
        select(IdentityRiskSnapshot)
        .options(selectinload(IdentityRiskSnapshot.indicators))
        .where(IdentityRiskSnapshot.identity_id == identity_id)
        .order_by(IdentityRiskSnapshot.calculated_at.desc(), IdentityRiskSnapshot.id.desc())
    )
    return list((await session.scalars(query)).all())


async def _latest_snapshots(
    session: AsyncSession, identity_id: uuid.UUID | None = None
) -> dict[str, IdentityRiskSnapshot]:
    query = (
        select(IdentityRiskSnapshot)
        .options(selectinload(IdentityRiskSnapshot.indicators))
        .order_by(IdentityRiskSnapshot.calculated_at.desc(), IdentityRiskSnapshot.id.desc())
    )
    if identity_id is not None:
        query = query.where(IdentityRiskSnapshot.identity_id == identity_id)
    rows = (await session.scalars(query)).all()
    latest: dict[str, IdentityRiskSnapshot] = {}
    for snapshot in rows:
        latest.setdefault(str(snapshot.identity_id), snapshot)
    return latest


def _snapshot_dedupe(identity_id: uuid.UUID, result: dict[str, Any]) -> str:
    window_bucket = result["window_end"].replace(minute=0, second=0, microsecond=0)
    payload = {
        "identity_id": str(identity_id),
        "config_hash": result["config_hash"],
        "calculation_version": result["calculation_version"],
        "window_bucket": window_bucket.isoformat(),
        "indicators": [
            {
                "key": indicator["key"],
                "evidence": sorted(f"{ref['type']}:{ref['id']}" for ref in indicator["evidence"]),
            }
            for indicator in result["indicators"]
        ],
    }
    encoded = json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


async def _refresh_behavior(
    session: AsyncSession,
    identity: Identity,
    events: list[dict[str, Any]],
    now: datetime,
) -> int:
    baseline, anomaly = build_behavior(str(identity.id), events, config, now)
    baseline_row = await session.scalar(
        select(IdentityBaseline).where(
            IdentityBaseline.identity_id == identity.id,
            IdentityBaseline.feature == baseline["feature"],
            IdentityBaseline.method_version == baseline["method_version"],
            IdentityBaseline.baseline_start == baseline["baseline_start"],
            IdentityBaseline.baseline_end == baseline["baseline_end"],
        )
    )
    if baseline_row is None:
        baseline_row = IdentityBaseline(
            identity_id=identity.id,
            feature=str(baseline["feature"]),
            method=str(baseline["method"]),
            method_version=str(baseline["method_version"]),
            baseline_start=baseline["baseline_start"],
            baseline_end=baseline["baseline_end"],
            sample_size=int(baseline["sample_size"]),
            parameters=dict(baseline["parameters"]),
            sufficiency=str(baseline["sufficiency"]),
            data_class=str(baseline["data_class"]),
        )
        session.add(baseline_row)
        await session.flush()
    created = 0
    if anomaly is not None:
        existing = await session.scalar(
            select(IdentityAnomaly).where(
                IdentityAnomaly.identity_id == identity.id,
                IdentityAnomaly.feature == anomaly["feature"],
                IdentityAnomaly.method_version == anomaly["method_version"],
                IdentityAnomaly.analysis_start == anomaly["analysis_start"],
                IdentityAnomaly.analysis_end == anomaly["analysis_end"],
            )
        )
        if existing is None:
            session.add(
                IdentityAnomaly(
                    identity_id=identity.id,
                    baseline_id=baseline_row.id,
                    feature=str(anomaly["feature"]),
                    method=str(anomaly["method"]),
                    method_version=str(anomaly["method_version"]),
                    analysis_start=anomaly["analysis_start"],
                    analysis_end=anomaly["analysis_end"],
                    observed=dict(anomaly["observed"]),
                    comparison=dict(anomaly["comparison"]),
                    reason=str(anomaly["reason"]),
                    sufficiency=str(anomaly["sufficiency"]),
                    evidence=list(anomaly["evidence"]),
                    data_class=str(anomaly["data_class"]),
                )
            )
            created = 1
    return created


async def recalculate_risk(
    session: AsyncSession,
    *,
    identity_id: uuid.UUID | None,
    actor_id: uuid.UUID,
    actor_ip: str | None,
) -> AnalyticsOperationResult:
    now = utc_now()
    behavior_now = now.replace(hour=23, minute=59, second=59, microsecond=999999)
    if identity_id is None:
        identities = list((await session.scalars(select(Identity))).all())
    else:
        identities = [await _get_identity(session, identity_id)]
    existing_dedupes = set((await session.scalars(select(IdentityRiskSnapshot.dedupe_key))).all())
    created = 0
    for identity in identities:
        _scope, events, alerts, observations = await _load_scope(
            session,
            identity_id=identity.id,
        )
        stored_correlations = await _load_correlations(
            session,
            identity_id=identity.id,
            target_identity_id=None,
            asset_id=None,
            basis=None,
            rule_id=None,
            start=None,
            end=None,
            limit=config.analytics_max_alerts,
            offset=0,
        )
        result = calculate_risk(
            {
                "id": identity.id,
                "kind": identity.kind,
                "display_name": identity.display_name,
                "normalized_name": identity.normalized_name,
                "privilege_tier": identity.privilege_tier,
                "last_logon_at": identity.last_logon_at,
                "data_class": identity.data_class,
            },
            events,
            alerts,
            [_correlation_view(value).model_dump(mode="json") for value in stored_correlations],
            observations,
            config,
            now,
        )
        dedupe_key = _snapshot_dedupe(identity.id, result)
        if dedupe_key not in existing_dedupes:
            snapshot = IdentityRiskSnapshot(
                identity_id=identity.id,
                dedupe_key=dedupe_key[:255],
                score=int(result["score"]),
                category=str(result["category"]),
                status=str(result["status"]),
                sufficiency=str(result["sufficiency"]),
                calculation_version=str(result["calculation_version"]),
                config_hash=str(result["config_hash"]),
                window_start=result["window_start"],
                window_end=result["window_end"],
                evidence_count=int(result["evidence_count"]),
                data_class=str(identity.data_class),
            )
            session.add(snapshot)
            await session.flush()
            for indicator in result["indicators"]:
                session.add(
                    IdentityRiskIndicator(
                        snapshot_id=snapshot.id,
                        key=str(indicator["key"]),
                        label=str(indicator["label"]),
                        contribution=int(indicator["contribution"]),
                        reason=str(indicator["reason"]),
                        evidence=list(indicator["evidence"]),
                        observation_kind=str(indicator["observation_kind"]),
                    )
                )
            existing_dedupes.add(dedupe_key)
            created += 1
        created += await _refresh_behavior(session, identity, events, behavior_now)
    await write_audit(
        session,
        action="analytics.risk_recalculated",
        actor_user_id=actor_id,
        target_type="identity" if identity_id is not None else "analytics",
        target_id=identity_id,
        source_ip=actor_ip,
        context={
            "identities_processed": len(identities),
            "records_created": created,
            "config_hash": config.config_hash,
        },
    )
    return AnalyticsOperationResult(
        action="risk_recalculate",
        scope="identity" if identity_id is not None else "all",
        identities_processed=len(identities),
        records_created=created,
        limitations=_LIMITATIONS,
    )


def _parse_reference_id(value: Any) -> uuid.UUID | None:
    try:
        return uuid.UUID(str(value))
    except (ValueError, TypeError, AttributeError):
        return None


async def replay_correlations(
    session: AsyncSession,
    *,
    actor_id: uuid.UUID,
    actor_ip: str | None,
    start: datetime | None = None,
    end: datetime | None = None,
) -> AnalyticsOperationResult:
    resolved_start, resolved_end = _window(start, end)
    _scope, events, alerts, observations = await _load_scope(
        session, start=resolved_start, end=resolved_end
    )
    correlations = build_correlations(events, alerts, observations, config)
    existing = set((await session.scalars(select(Correlation.dedupe_key))).all())
    created = 0
    for correlation in correlations:
        if correlation["dedupe_key"] in existing:
            continue
        row = Correlation(
            dedupe_key=correlation["dedupe_key"],
            rule_id=str(correlation["rule_id"]),
            rule_version=str(correlation["rule_version"]),
            basis=str(correlation["basis"]),
            strength=str(correlation["strength"]),
            identity_id=_parse_reference_id(correlation["identity_id"]),
            target_identity_id=_parse_reference_id(correlation["target_identity_id"]),
            asset_id=_parse_reference_id(correlation["asset_id"]),
            window_start=correlation["window_start"],
            window_end=correlation["window_end"],
            identifiers=dict(correlation["identifiers"]),
            summary=str(correlation["summary"]),
            evidence_count=int(correlation["evidence_count"]),
            data_class=str(correlation["data_class"]),
        )
        session.add(row)
        await session.flush()
        for evidence in correlation["evidence"]:
            record_type = str(evidence["type"])
            record_id = _parse_reference_id(evidence["id"])
            if record_type not in _GRAPH_RECORD_TYPES or record_id is None:
                continue
            existing_evidence = await session.scalar(
                select(CorrelationEvidence).where(
                    CorrelationEvidence.correlation_id == row.id,
                    CorrelationEvidence.record_type == record_type,
                    CorrelationEvidence.record_id == record_id,
                )
            )
            if existing_evidence is not None:
                continue
            session.add(
                CorrelationEvidence(
                    correlation_id=row.id,
                    record_type=record_type,
                    record_id=record_id,
                    role=str(evidence["role"]),
                    summary={"source": str(evidence.get("type"))},
                )
            )
        existing.add(str(correlation["dedupe_key"]))
        created += 1
    await write_audit(
        session,
        action="analytics.correlation_replayed",
        actor_user_id=actor_id,
        target_type="analytics",
        source_ip=actor_ip,
        context={
            "correlations_evaluated": len(correlations),
            "records_created": created,
            "window_start": resolved_start.isoformat(),
            "window_end": resolved_end.isoformat(),
        },
    )
    return AnalyticsOperationResult(
        action="correlation_replay",
        scope="all",
        identities_processed=0,
        records_created=created,
        limitations=_LIMITATIONS
        + ["Inferred evidence without a UUID record is summarized but not stored as a typed edge."],
    )


async def risk_overview(
    session: AsyncSession,
    *,
    limit: int,
    cursor: str | None,
    category: str | None,
    status: str | None,
) -> RiskOverviewResponse:
    offset = _offset(cursor)
    snapshots = await _latest_snapshots(session)
    names = await _identity_names(session)
    items: list[RiskOverviewItem] = []
    for identity_id, snapshot in snapshots.items():
        if category and snapshot.category != category:
            continue
        if status and snapshot.status != status:
            continue
        items.append(
            RiskOverviewItem(
                identity_id=identity_id,
                identity_name=names.get(identity_id, identity_id),
                data_class=cast(Any, snapshot.data_class),
                score=snapshot.score,
                category=cast(Any, snapshot.category),
                status=cast(Any, snapshot.status),
                sufficiency=cast(Any, snapshot.sufficiency),
                calculated_at=snapshot.calculated_at,
                top_indicators=[indicator.key for indicator in snapshot.indicators[:5]],
            )
        )
    items.sort(key=lambda item: (item.score, item.identity_id), reverse=True)
    page = items[offset : offset + limit]
    return RiskOverviewResponse(
        items=page,
        next_cursor=str(offset + limit) if len(items) > offset + limit else None,
        limitations=_LIMITATIONS,
    )


async def risk_profile(session: AsyncSession, identity_id: uuid.UUID) -> IdentityRiskProfileView:
    identity = await _get_identity(session, identity_id)
    now = utc_now()
    _scope, events, alerts, observations = await _load_scope(
        session, identity_id=identity_id, event_limit=config.analytics_max_events
    )
    snapshots = await _identity_snapshots(session, identity_id)
    latest = snapshots[0] if snapshots else None
    if latest is not None:
        score = latest.score
        category = cast(Any, latest.category)
        risk_status = cast(Any, latest.status)
        sufficiency = cast(Any, latest.sufficiency)
        calculated_at = latest.calculated_at
        calculation_version = latest.calculation_version
        config_hash = latest.config_hash
        indicators = _indicator_views(latest)
        history = [_snapshot_view(value) for value in snapshots]
    else:
        correlations = await _load_correlations(
            session,
            identity_id=identity_id,
            target_identity_id=identity_id,
            asset_id=None,
            basis=None,
            rule_id=None,
            start=None,
            end=None,
            limit=config.analytics_max_alerts,
            offset=0,
        )
        unique_correlations = {str(value.id): value for value in correlations}
        result = calculate_risk(
            {
                "id": identity.id,
                "kind": identity.kind,
                "display_name": identity.display_name,
                "normalized_name": identity.normalized_name,
                "privilege_tier": identity.privilege_tier,
                "last_logon_at": identity.last_logon_at,
                "data_class": identity.data_class,
            },
            events,
            alerts,
            [
                _correlation_view(value).model_dump(mode="json")
                for value in unique_correlations.values()
            ],
            observations,
            config,
            now,
        )
        score = int(result["score"])
        category = result["category"]
        risk_status = result["status"]
        sufficiency = result["sufficiency"]
        calculated_at = now
        calculation_version = str(result["calculation_version"])
        config_hash = str(result["config_hash"])
        indicators = [
            RiskIndicatorView(
                key=str(item["key"]),
                label=str(item["label"]),
                contribution=int(item["contribution"]),
                reason=str(item["reason"]),
                evidence=[EvidenceRef.model_validate(value) for value in item["evidence"]],
                observation_kind=cast(Literal["observed", "potential"], item["observation_kind"]),
            )
            for item in result["indicators"]
        ]
        history = []
    asset_ids = sorted(
        {str(event["asset_id"]) for event in events if event.get("asset_id") is not None}
    )
    evidence: list[EvidenceRef] = []
    for indicator in indicators:
        evidence.extend(indicator.evidence)
    limitations = list(_LIMITATIONS)
    if latest is None:
        limitations.append(
            "No persisted snapshot exists; this profile is a read-only deterministic calculation."
        )
    return IdentityRiskProfileView(
        identity_id=str(identity.id),
        identity_source=identity.source,
        display_name=identity.display_name or identity.normalized_name,
        account_name=identity.sam_account_name or identity.normalized_name,
        privileged_status=(
            "verified"
            if identity.kind == "privileged_user"
            or (identity.privilege_tier or "").lower() in config.privileged_tiers
            else "unknown"
        ),
        associated_assets=asset_ids,
        related_alert_count=len(alerts),
        related_event_count=len(events),
        current_score=score,
        current_category=category,
        risk_status=risk_status,
        sufficiency=sufficiency,
        calculation_version=calculation_version,
        config_hash=config_hash,
        last_calculated_at=calculated_at,
        last_activity_at=max(
            (
                event["occurred_at"]
                for event in events
                if isinstance(event["occurred_at"], datetime)
            ),
            default=None,
        ),
        data_class=cast(Any, identity.data_class),
        data_source=identity.source,
        indicators=indicators,
        history=history,
        evidence=evidence[:100],
        limitations=limitations,
    )


def _anomaly_view(row: IdentityAnomaly, identity_name: str) -> BehaviorAnomalyView:
    return BehaviorAnomalyView(
        id=str(row.id),
        identity_id=str(row.identity_id),
        identity_name=identity_name,
        feature=row.feature,
        method=row.method,
        method_version=row.method_version,
        analysis_start=row.analysis_start,
        analysis_end=row.analysis_end,
        observed=dict(row.observed),
        comparison=dict(row.comparison),
        reason=row.reason,
        sufficiency=cast(Any, row.sufficiency),
        evidence=[EvidenceRef.model_validate(value) for value in row.evidence],
        data_class=cast(Any, row.data_class),
        detected_at=row.detected_at,
    )


async def list_anomalies(
    session: AsyncSession,
    *,
    limit: int,
    cursor: str | None,
    identity_id: uuid.UUID | None,
) -> BehaviorAnomalyListResponse:
    offset = _offset(cursor)
    query = select(IdentityAnomaly).order_by(
        IdentityAnomaly.detected_at.desc(), IdentityAnomaly.id.desc()
    )
    if identity_id is not None:
        query = query.where(IdentityAnomaly.identity_id == identity_id)
    rows = (await session.scalars(query.offset(offset).limit(limit + 1))).all()
    names = await _identity_names(session)
    items = [
        _anomaly_view(row, names.get(str(row.identity_id), str(row.identity_id)))
        for row in rows[:limit]
    ]
    return BehaviorAnomalyListResponse(
        items=items,
        next_cursor=_next_cursor(offset, limit, len(rows)),
        limitations=_LIMITATIONS
        + ["Anomalies are statistical observations and are not alerts or confirmed detections."],
    )


async def list_correlations(
    session: AsyncSession,
    *,
    limit: int,
    cursor: str | None,
    identity_id: uuid.UUID | None,
    asset_id: uuid.UUID | None,
    basis: str | None,
    rule_id: str | None,
    start: datetime | None,
    end: datetime | None,
) -> CorrelationListResponse:
    offset = _offset(cursor)
    rows = await _load_correlations(
        session,
        identity_id=identity_id,
        target_identity_id=None,
        asset_id=asset_id,
        basis=basis,
        rule_id=rule_id,
        start=start,
        end=end,
        limit=limit + 1,
        offset=offset,
    )
    return CorrelationListResponse(
        items=[_correlation_view(row) for row in rows[:limit]],
        next_cursor=_next_cursor(offset, limit, len(rows)),
        limitations=_LIMITATIONS,
    )


async def correlation_graph(
    session: AsyncSession,
    *,
    identity_id: uuid.UUID | None,
    asset_id: uuid.UUID | None,
    basis: str | None,
    start: datetime | None,
    end: datetime | None,
    limit: int,
) -> GraphResponse:
    correlations = await _load_correlations(
        session,
        identity_id=identity_id,
        target_identity_id=identity_id,
        asset_id=asset_id,
        basis=basis,
        rule_id=None,
        start=start,
        end=end,
        limit=limit,
        offset=0,
    )
    if identity_id is not None:
        await _get_identity(session, identity_id)
    if asset_id is not None:
        await _get_asset(session, asset_id)
    identity_map = await _identity_names(session)
    asset_map = await _asset_names(session)
    event_ids = {
        evidence.record_id
        for correlation in correlations
        for evidence in correlation.evidence
        if evidence.record_type == "event"
    }
    alert_ids = {
        evidence.record_id
        for correlation in correlations
        for evidence in correlation.evidence
        if evidence.record_type == "alert"
    }
    event_labels: dict[str, str] = {}
    if event_ids:
        rows = (
            await session.scalars(select(NormalizedEvent).where(NormalizedEvent.id.in_(event_ids)))
        ).all()
        event_labels = {str(row.id): f"{row.event_code} {row.action}" for row in rows}
    alert_labels: dict[str, str] = {}
    if alert_ids:
        rows = (
            await session.scalars(
                select(Alert).options(selectinload(Alert.rule)).where(Alert.id.in_(alert_ids))
            )
        ).all()
        alert_labels = {str(row.id): row.title for row in rows}
    snapshots = await _latest_snapshots(session)
    nodes: dict[str, GraphNodeView] = {}
    edges: dict[str, GraphEdgeView] = {}

    def add_node(
        identifier: str,
        node_type: Literal["identity", "asset", "alert", "event", "privilege_observation"],
        label: str,
        data_class: str,
        risk_category: Any = None,
        details: dict[str, Any] | None = None,
    ) -> None:
        if identifier not in nodes:
            nodes[identifier] = GraphNodeView(
                id=identifier,
                type=node_type,
                label=label[:200],
                risk_category=risk_category,
                data_class=cast(Any, data_class),
                details=details or {},
            )

    for correlation in correlations:
        anchor: str | None = None
        if correlation.identity_id is not None:
            anchor = str(correlation.identity_id)
            snapshot = snapshots.get(anchor)
            add_node(
                anchor,
                "identity",
                identity_map.get(anchor, anchor),
                correlation.data_class,
                snapshot.category if snapshot is not None else None,
                {"source": "correlation.identity_id"},
            )
        if correlation.asset_id is not None and anchor is None:
            anchor = str(correlation.asset_id)
            add_node(
                anchor,
                "asset",
                asset_map.get(anchor, anchor),
                correlation.data_class,
                details={"source": "correlation.asset_id"},
            )
        for evidence in correlation.evidence:
            identifier = str(evidence.record_id)
            record_type = evidence.record_type
            if record_type in {"identity", "asset"}:
                continue
            if record_type == "identity":
                label = identity_map.get(identifier, identifier)
            elif record_type == "asset":
                label = asset_map.get(identifier, identifier)
            elif record_type == "event":
                label = event_labels.get(identifier, identifier)
            elif record_type == "alert":
                label = alert_labels.get(identifier, identifier)
            else:
                label = identifier
            add_node(
                identifier,
                cast(
                    Literal["identity", "asset", "alert", "event", "privilege_observation"],
                    record_type,
                ),
                label,
                correlation.data_class,
                details={"evidence_role": evidence.role, "summary": dict(evidence.summary)},
            )
            if anchor is None:
                anchor = identifier
            if anchor == identifier:
                continue
            edge_id = f"{correlation.id}:{anchor}:{identifier}:{evidence.role}"
            edges[edge_id] = GraphEdgeView(
                id=edge_id[:255],
                source=anchor,
                target=identifier,
                label=correlation.rule_id,
                basis=cast(Any, correlation.basis),
                strength=cast(Any, correlation.strength),
                rule_id=correlation.rule_id,
                correlation_id=str(correlation.id),
                evidence_count=correlation.evidence_count,
                window_start=correlation.window_start,
                window_end=correlation.window_end,
            )
    return GraphResponse(
        nodes=list(nodes.values()),
        edges=list(edges.values()),
        limitations=_LIMITATIONS
        + ["Edges express stored correlation evidence, not exploitation or response readiness."],
    )


def _zone(display_timezone: str) -> ZoneInfo:
    try:
        return ZoneInfo(display_timezone)
    except (ZoneInfoNotFoundError, ValueError) as exc:
        raise AppError(400, "analytics.invalid_timezone", "display timezone is not valid") from exc


def _encode_timeline_cursor(occurred_at: datetime, event_id: uuid.UUID) -> str:
    raw = f"{occurred_at.isoformat()}|{event_id}"
    return base64.urlsafe_b64encode(raw.encode("utf-8")).decode("ascii")


def _decode_timeline_cursor(cursor: str) -> tuple[datetime, uuid.UUID]:
    try:
        padded = cursor + "=" * (-len(cursor) % 4)
        raw = base64.urlsafe_b64decode(padded.encode("ascii")).decode("utf-8")
        timestamp, identifier = raw.rsplit("|", 1)
        parsed = datetime.fromisoformat(timestamp)
        parsed = parsed.replace(tzinfo=UTC) if parsed.tzinfo is None else parsed.astimezone(UTC)
        return parsed, uuid.UUID(identifier)
    except (ValueError, UnicodeDecodeError, binascii.Error) as exc:
        raise AppError(400, "analytics.invalid_cursor", "pagination cursor is not valid") from exc


async def build_timeline_response(
    session: AsyncSession,
    *,
    identity_id: uuid.UUID | None,
    asset_id: uuid.UUID | None,
    start: datetime | None,
    end: datetime | None,
    limit: int,
    cursor: str | None,
    display_timezone: str,
    severity: str | None,
    search: str | None,
) -> TimelineResponse:
    _zone(display_timezone)
    identity = await _get_identity(session, identity_id) if identity_id is not None else None
    asset = await _get_asset(session, asset_id) if asset_id is not None else None
    events = await _load_events(
        session,
        identity=identity,
        asset=asset,
        start=start,
        end=end,
        limit=config.analytics_max_events,
    )
    if cursor is not None:
        cursor_at, cursor_id = _decode_timeline_cursor(cursor)
        events = [
            event
            for event in events
            if event.occurred_at < cursor_at
            or (event.occurred_at == cursor_at and event.id < cursor_id)
        ]
    alerts = await _load_alerts(
        session,
        identity=identity,
        asset=asset,
        start=start,
        end=end,
        limit=config.analytics_max_alerts,
    )
    event_records = [_event_record(event) for event in events]
    alert_records = [
        _alert_record(alert, _data_class_from_events(event_records)) for alert in alerts
    ]
    correlations = await _load_correlations(
        session,
        identity_id=identity_id,
        target_identity_id=identity_id,
        asset_id=asset_id,
        basis=None,
        rule_id=None,
        start=start,
        end=end,
        limit=config.analytics_max_alerts,
        offset=0,
    )
    entries = build_timeline(
        event_records,
        alert_records,
        [_correlation_view(value).model_dump(mode="json") for value in correlations],
        display_timezone=display_timezone,
    )
    if severity:
        entries = [entry for entry in entries if entry["severity"] == severity]
    if search:
        needle = search.casefold()
        entries = [entry for entry in entries if needle in entry["evidence_summary"].casefold()]
    page = entries[:limit]
    next_cursor = None
    if len(entries) > limit and page:
        last = page[-1]
        if isinstance(last["occurred_at"], datetime):
            next_cursor = _encode_timeline_cursor(last["occurred_at"], uuid.UUID(last["event_id"]))
    return TimelineResponse(
        items=[TimelineEntryView.model_validate(entry) for entry in page],
        next_cursor=next_cursor,
        limitations=_LIMITATIONS
        + [
            "This is a reconstructed investigation sequence, not a proven attack chain.",
            "Clock-skew and missing timestamps are preserved from stored records.",
        ],
    )


async def privilege_exposure(
    session: AsyncSession, identity_id: uuid.UUID
) -> PrivilegeExposureView:
    identity = await _get_identity(session, identity_id)
    _scope, events, alerts, observations = await _load_scope(session, identity_id=identity_id)
    snapshots = await _latest_snapshots(session, identity_id)
    snapshot = snapshots.get(str(identity_id))
    result = analyze_privilege_exposure(
        {
            "id": identity.id,
            "display_name": identity.display_name,
            "normalized_name": identity.normalized_name,
            "privilege_tier": identity.privilege_tier,
            "kind": identity.kind,
            "data_class": identity.data_class,
        },
        events,
        alerts,
        observations,
        _snapshot_view(snapshot).model_dump(mode="json") if snapshot is not None else None,
        config,
    )
    return PrivilegeExposureView(
        identity_id=str(identity.id),
        identity_name=identity.display_name or identity.normalized_name,
        privilege_status=result["privilege_status"],
        privilege_basis=[EvidenceRef.model_validate(value) for value in result["privilege_basis"]],
        privilege_tier=result["privilege_tier"],
        assessment=str(result["assessment"]),
        related_asset_ids=list(result["related_asset_ids"]),
        related_event_ids=list(result["related_event_ids"]),
        related_alert_ids=list(result["related_alert_ids"]),
        risk_score=result["risk_score"],
        risk_category=result["risk_category"] if result["risk_category"] else None,
        data_class=result["data_class"],
        method_version=str(result["method_version"]),
    )


async def privilege_exposure_list(
    session: AsyncSession,
    *,
    limit: int,
    cursor: str | None,
    verified_only: bool,
) -> PrivilegeExposureListResponse:
    offset = _offset(cursor)
    identities = list(
        (await session.scalars(select(Identity).order_by(Identity.normalized_name))).all()
    )
    items: list[PrivilegeExposureView] = []
    for identity in identities[offset : offset + limit]:
        if verified_only and not (
            identity.kind == "privileged_user"
            or (identity.privilege_tier or "").lower() in config.privileged_tiers
        ):
            continue
        items.append(await privilege_exposure(session, identity.id))
    return PrivilegeExposureListResponse(
        items=items,
        next_cursor=str(offset + limit) if len(identities) > offset + limit else None,
        limitations=_LIMITATIONS
        + ["Privileged status is unknown unless stored inventory or evidence verifies it."],
    )


async def identity_investigation(
    session: AsyncSession, identity_id: uuid.UUID
) -> IdentityInvestigationView:
    identity = await _get_identity(session, identity_id)
    profile = await risk_profile(session, identity_id)
    correlation_rows = await _load_correlations(
        session,
        identity_id=identity_id,
        target_identity_id=identity_id,
        asset_id=None,
        basis=None,
        rule_id=None,
        start=None,
        end=None,
        limit=100,
        offset=0,
    )
    timeline = await build_timeline_response(
        session,
        identity_id=identity_id,
        asset_id=None,
        start=None,
        end=None,
        limit=100,
        cursor=None,
        display_timezone="UTC",
        severity=None,
        search=None,
    )
    anomalies = await list_anomalies(session, limit=50, cursor=None, identity_id=identity_id)
    exposure = await privilege_exposure(session, identity_id)
    return IdentityInvestigationView(
        identity_id=str(identity.id),
        identity_name=identity.display_name or identity.normalized_name,
        risk=profile,
        correlations=[_correlation_view(row) for row in correlation_rows],
        timeline=timeline.items,
        anomalies=anomalies.items,
        privilege=exposure,
        limitations=_LIMITATIONS
        + ["Investigation output is a bounded summary; use list endpoints for full pagination."],
    )


async def asset_investigation(session: AsyncSession, asset_id: uuid.UUID) -> AssetInvestigationView:
    asset = await _get_asset(session, asset_id)
    correlation_rows = await _load_correlations(
        session,
        identity_id=None,
        target_identity_id=None,
        asset_id=asset_id,
        basis=None,
        rule_id=None,
        start=None,
        end=None,
        limit=100,
        offset=0,
    )
    timeline = await build_timeline_response(
        session,
        identity_id=None,
        asset_id=asset_id,
        start=None,
        end=None,
        limit=100,
        cursor=None,
        display_timezone="UTC",
        severity=None,
        search=None,
    )
    return AssetInvestigationView(
        asset_id=str(asset.id),
        asset_name=asset.hostname or asset.normalized_name,
        correlations=[_correlation_view(row) for row in correlation_rows],
        timeline=timeline.items,
        limitations=_LIMITATIONS
        + ["Asset investigation does not assert endpoint liveness or ownership."],
    )
