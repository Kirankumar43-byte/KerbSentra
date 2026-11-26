from __future__ import annotations

import hashlib
import json
import uuid
from collections import defaultdict
from datetime import datetime, timedelta
from typing import Any

from app.analytics.config import AnalyticsConfig

CORRELATION_RULE_VERSION = "v1"
_NAMESPACE = uuid.UUID("4d2b5f8e-3a6c-4d1f-9c2e-7a8b6f0d1e42")

Correlation = dict[str, Any]


def _text(value: Any) -> str:
    return str(value or "").strip().lower()


def _event_time(record: dict[str, Any]) -> datetime | None:
    value = record.get("occurred_at") or record.get("observed_at")
    return value if isinstance(value, datetime) else None


def _identity_key(record: dict[str, Any]) -> str:
    identifier = record.get("identity_id")
    if identifier is not None:
        return f"id:{identifier}"
    name = _text(record.get("identity_name"))
    return f"name:{name}" if name else ""


def _asset_key(record: dict[str, Any]) -> str:
    identifier = record.get("asset_id")
    if identifier is not None:
        return f"id:{identifier}"
    name = _text(record.get("asset_name"))
    return f"name:{name}" if name else ""


def _is_direct(records: list[dict[str, Any]]) -> bool:
    return all(record.get("identity_id") is not None for record in records)


def _data_class(records: list[dict[str, Any]]) -> str:
    classes = {str(record.get("data_class", "synthetic_fixture")) for record in records}
    if "lab_live" in classes:
        return "lab_live"
    if "demo" in classes and classes == {"demo"}:
        return "demo"
    return "synthetic_fixture"


def _reference(kind: str, identifier: Any, role: str) -> dict[str, str]:
    return {"type": kind, "id": str(identifier), "role": role}


def _make_correlation(
    rule_id: str,
    records: list[dict[str, Any]],
    evidence: list[dict[str, str]],
    identifiers: dict[str, Any],
    summary: str,
    window_start: datetime,
    window_end: datetime,
    basis: str,
    identity_id: Any = None,
    target_identity_id: Any = None,
    asset_id: Any = None,
) -> Correlation:
    ordered = sorted(evidence, key=lambda value: (value["type"], value["id"], value["role"]))
    fingerprint = hashlib.sha256(
        json.dumps(ordered, sort_keys=True, separators=(",", ":")).encode("utf-8")
    ).hexdigest()
    dedupe_key = "|".join(
        [
            rule_id,
            fingerprint[:32],
            window_start.isoformat(),
            window_end.isoformat(),
        ]
    )
    strength = (
        "high"
        if len(evidence) >= 4 and basis == "observed"
        else ("moderate" if basis == "observed" else "low")
    )
    return {
        "id": str(uuid.uuid5(_NAMESPACE, dedupe_key)),
        "dedupe_key": dedupe_key[:255],
        "rule_id": rule_id,
        "rule_version": CORRELATION_RULE_VERSION,
        "basis": basis,
        "strength": strength,
        "identity_id": str(identity_id) if identity_id is not None else None,
        "target_identity_id": str(target_identity_id) if target_identity_id is not None else None,
        "asset_id": str(asset_id) if asset_id is not None else None,
        "window_start": window_start,
        "window_end": window_end,
        "identifiers": identifiers,
        "summary": summary,
        "evidence": ordered,
        "evidence_count": len(ordered),
        "data_class": _data_class(records),
    }


def _auth_failure_sequence(
    events: list[dict[str, Any]], config: AnalyticsConfig
) -> list[Correlation]:
    grouped: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for event in events:
        key = _identity_key(event)
        if key:
            grouped[key].append(event)
    results: list[Correlation] = []
    failure_window = timedelta(minutes=config.correlation_auth_failure_window_minutes)
    for key, values in grouped.items():
        ordered = sorted(
            values, key=lambda item: (_event_time(item) or datetime.min, str(item.get("id")))
        )
        failures = [
            event for event in ordered if str(event.get("outcome", "")).lower() == "failure"
        ]
        successes = [
            event for event in ordered if str(event.get("outcome", "")).lower() == "success"
        ]
        if len(failures) < config.risk_min_auth_failures:
            continue
        window_failed = failures[-config.risk_min_auth_failures :]
        start = _event_time(window_failed[0])
        end = _event_time(window_failed[-1])
        if start is None or end is None:
            continue
        following = [
            event
            for event in successes
            if start <= (_event_time(event) or start) <= end + failure_window
        ]
        if not following:
            continue
        success = following[0]
        success_time = _event_time(success) or end
        records = [*window_failed, success]
        results.append(
            _make_correlation(
                "KS-COR-001",
                records,
                [
                    _reference("event", event.get("id"), "authentication_failure")
                    for event in window_failed
                ]
                + [_reference("event", success.get("id"), "subsequent_success")],
                {
                    "identity": key,
                    "failure_count": len(window_failed),
                    "sequence": "failures_then_success",
                },
                "Repeated authentication failures followed by a success",
                start,
                success_time,
                "observed" if _is_direct(records) else "inferred",
                identity_id=next(
                    (event.get("identity_id") for event in records if event.get("identity_id")),
                    None,
                ),
            )
        )
    return results


def _multiple_alerts(alerts: list[dict[str, Any]], config: AnalyticsConfig) -> list[Correlation]:
    grouped: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for alert in alerts:
        key = _identity_key(alert)
        if key:
            grouped[key].append(alert)
    results: list[Correlation] = []
    window = timedelta(minutes=config.correlation_window_minutes)
    for key, values in grouped.items():
        ordered = sorted(
            values, key=lambda item: (_event_time(item) or datetime.min, str(item.get("id")))
        )
        for index, first in enumerate(ordered):
            first_time = _event_time(first)
            if first_time is None:
                continue
            related = [
                alert
                for alert in ordered[index + 1 :]
                if first_time <= (_event_time(alert) or first_time) <= first_time + window
            ]
            if not related:
                continue
            records = [first, *related]
            results.append(
                _make_correlation(
                    "KS-COR-002",
                    records,
                    [_reference("alert", alert.get("id"), "related_alert") for alert in records],
                    {"identity": key, "alert_count": len(records)},
                    "Multiple alerts associated with one identity within a bounded window",
                    first_time,
                    max(_event_time(alert) or first_time for alert in records),
                    "observed" if _is_direct(records) else "inferred",
                    identity_id=next(
                        (alert.get("identity_id") for alert in records if alert.get("identity_id")),
                        None,
                    ),
                )
            )
    return results


def _identity_asset_events(
    events: list[dict[str, Any]], config: AnalyticsConfig
) -> list[Correlation]:
    grouped: dict[tuple[str, str], list[dict[str, Any]]] = defaultdict(list)
    for event in events:
        key = (_identity_key(event), _asset_key(event))
        if all(key):
            grouped[key].append(event)
    results: list[Correlation] = []
    window = timedelta(minutes=config.correlation_window_minutes)
    for (identity, asset), values in grouped.items():
        ordered = sorted(
            values, key=lambda item: (_event_time(item) or datetime.min, str(item.get("id")))
        )
        for index, first in enumerate(ordered):
            first_time = _event_time(first)
            if first_time is None:
                continue
            related = [
                event
                for event in ordered[index + 1 :]
                if first_time <= (_event_time(event) or first_time) <= first_time + window
            ]
            if not related:
                continue
            records = [first, *related]
            results.append(
                _make_correlation(
                    "KS-COR-003",
                    records,
                    [_reference("event", event.get("id"), "linked_event") for event in records],
                    {"identity": identity, "asset": asset, "event_count": len(records)},
                    "Events linked to the same identity and asset within a bounded window",
                    first_time,
                    max(_event_time(event) or first_time for event in records),
                    "observed" if _is_direct(records) else "inferred",
                    identity_id=next(
                        (event.get("identity_id") for event in records if event.get("identity_id")),
                        None,
                    ),
                    asset_id=next(
                        (event.get("asset_id") for event in records if event.get("asset_id")),
                        None,
                    ),
                )
            )
    return results


def _privilege_then_activity(
    observations: list[dict[str, Any]],
    events: list[dict[str, Any]],
    config: AnalyticsConfig,
) -> list[Correlation]:
    grouped_events: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for event in events:
        key = _identity_key(event)
        if key:
            grouped_events[key].append(event)
    results: list[Correlation] = []
    window = timedelta(minutes=config.correlation_window_minutes)
    for observation in observations:
        key = _identity_key(observation)
        observed_at = _event_time(observation)
        if not key or observed_at is None:
            continue
        following = [
            event
            for event in grouped_events.get(key, [])
            if observed_at <= (_event_time(event) or observed_at) <= observed_at + window
        ]
        if not following:
            continue
        records = [observation, *following]
        results.append(
            _make_correlation(
                "KS-COR-004",
                records,
                [_reference("privilege_observation", observation.get("id"), "privilege_change")]
                + [
                    _reference("event", event.get("id"), "subsequent_activity")
                    for event in following
                ],
                {"identity": key, "observation": observation.get("observation_type")},
                "Privilege change followed by activity linked to the same identity",
                observed_at,
                max(_event_time(event) or observed_at for event in following),
                "observed" if observation.get("identity_id") is not None else "inferred",
                identity_id=observation.get("identity_id"),
            )
        )
    return results


def _multi_endpoint_activity(
    events: list[dict[str, Any]], config: AnalyticsConfig
) -> list[Correlation]:
    grouped: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for event in events:
        key = _identity_key(event)
        asset = _asset_key(event)
        if key and asset:
            grouped[key].append(event)
    results: list[Correlation] = []
    window = timedelta(minutes=config.correlation_window_minutes)
    for key, values in grouped.items():
        ordered = sorted(
            values, key=lambda item: (_event_time(item) or datetime.min, str(item.get("id")))
        )
        for index, first in enumerate(ordered):
            first_time = _event_time(first)
            if first_time is None:
                continue
            related = [
                event
                for event in ordered[index + 1 :]
                if first_time <= (_event_time(event) or first_time) <= first_time + window
            ]
            assets = {_asset_key(event) for event in [first, *related] if _asset_key(event)}
            if len(assets) < 2:
                continue
            records = [first, *related]
            results.append(
                _make_correlation(
                    "KS-COR-005",
                    records,
                    [
                        _reference("event", event.get("id"), "endpoint_association")
                        for event in records
                    ],
                    {"identity": key, "asset_count": len(assets)},
                    "Multiple endpoints associated with identity activity in a bounded window",
                    first_time,
                    max(_event_time(event) or first_time for event in records),
                    "observed" if _is_direct(records) else "inferred",
                    identity_id=next(
                        (event.get("identity_id") for event in records if event.get("identity_id")),
                        None,
                    ),
                )
            )
    return results


def _shared_source_ip(events: list[dict[str, Any]], config: AnalyticsConfig) -> list[Correlation]:
    grouped: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for event in events:
        source_ip = event.get("source_ip")
        if source_ip is not None:
            grouped[str(source_ip)].append(event)
    results: list[Correlation] = []
    window = timedelta(minutes=config.correlation_window_minutes)
    for source_ip, values in grouped.items():
        ordered = sorted(
            values, key=lambda item: (_event_time(item) or datetime.min, str(item.get("id")))
        )
        identities = {_identity_key(event) for event in ordered if _identity_key(event)}
        if len(identities) < 2:
            continue
        first_time = _event_time(ordered[0])
        last_time = _event_time(ordered[-1])
        if first_time is None or last_time is None or last_time - first_time > window:
            continue
        records = ordered
        results.append(
            _make_correlation(
                "KS-COR-006",
                records,
                [_reference("event", event.get("id"), "shared_source_ip") for event in records],
                {"source_ip": source_ip, "identity_count": len(identities)},
                "Distinct identities observed from the same source address",
                first_time,
                last_time,
                "observed" if _is_direct(records) else "inferred",
            )
        )
    return results


def build_correlations(
    events: list[dict[str, Any]],
    alerts: list[dict[str, Any]],
    privilege_observations: list[dict[str, Any]],
    config: AnalyticsConfig,
) -> list[Correlation]:
    correlations = [
        *_auth_failure_sequence(events, config),
        *_multiple_alerts(alerts, config),
        *_identity_asset_events(events, config),
        *_privilege_then_activity(privilege_observations, events, config),
        *_multi_endpoint_activity(events, config),
        *_shared_source_ip(events, config),
    ]
    unique: dict[str, Correlation] = {}
    for correlation in correlations:
        unique.setdefault(correlation["dedupe_key"], correlation)
    return sorted(
        unique.values(),
        key=lambda value: (value["window_start"], value["rule_id"], value["dedupe_key"]),
    )
