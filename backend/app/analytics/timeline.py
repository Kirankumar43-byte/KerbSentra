from __future__ import annotations

from datetime import UTC, datetime
from typing import Any
from zoneinfo import ZoneInfo

TIMELINE_METHOD_VERSION = "phase7-timeline-v1"
_SEVERITY_RANK = {"low": 1, "medium": 2, "high": 3, "critical": 4}


def _text(value: Any) -> str:
    return str(value or "")


def _display_time(value: datetime | None, zone: ZoneInfo) -> str | None:
    if value is None:
        return None
    return value.astimezone(zone).isoformat()


def build_timeline(
    events: list[dict[str, Any]],
    alerts: list[dict[str, Any]],
    correlations: list[dict[str, Any]],
    display_timezone: str = "UTC",
) -> list[dict[str, Any]]:
    zone = ZoneInfo(display_timezone)
    alerts_by_event: dict[str, list[dict[str, Any]]] = {}
    for alert in alerts:
        for event_id in alert.get("evidence_event_ids", []):
            alerts_by_event.setdefault(str(event_id), []).append(alert)

    correlations_by_event: dict[str, list[str]] = {}
    for correlation in correlations:
        for evidence in correlation.get("evidence", []):
            if evidence.get("type") == "event":
                correlations_by_event.setdefault(str(evidence.get("id")), []).append(
                    str(correlation.get("id"))
                )

    entries: list[dict[str, Any]] = []
    for event in events:
        raw_id = event.get("id")
        event_id = str(raw_id) if raw_id is not None else ""
        if not event_id:
            continue
        occurred_at = event.get("occurred_at")
        has_timestamp = isinstance(occurred_at, datetime)
        skew = event.get("clock_skew_seconds")
        reliability = "missing"
        if has_timestamp:
            reliability = (
                "clock_skew" if isinstance(skew, (int, float)) and abs(skew) > 60 else "reliable"
            )
        related_alerts = alerts_by_event.get(event_id, [])
        severity = max(
            (
                _text(alert.get("severity")).lower()
                for alert in related_alerts
                if _text(alert.get("severity")).lower() in _SEVERITY_RANK
            ),
            key=lambda value: _SEVERITY_RANK[value],
            default=None,
        )
        detection_reference = next(
            (_text(alert.get("rule_key")) for alert in related_alerts if alert.get("rule_key")),
            None,
        )
        entries.append(
            {
                "method_version": TIMELINE_METHOD_VERSION,
                "source_event_id": event_id,
                "event_id": event_id,
                "occurred_at": occurred_at if has_timestamp else None,
                "display_occurred_at": _display_time(occurred_at if has_timestamp else None, zone),
                "display_timezone": display_timezone,
                "alert_ids": [str(alert.get("id")) for alert in related_alerts if alert.get("id")],
                "identity_id": (
                    str(event.get("identity_id")) if event.get("identity_id") is not None else None
                ),
                "identity_name": event.get("identity_name"),
                "asset_id": str(event.get("asset_id"))
                if event.get("asset_id") is not None
                else None,
                "asset_name": event.get("asset_name"),
                "event_source": event.get("provider"),
                "event_code": event.get("event_code"),
                "action": event.get("action"),
                "outcome": event.get("outcome"),
                "severity": severity,
                "detection_reference": detection_reference,
                "correlation_ids": sorted(set(correlations_by_event.get(event_id, []))),
                "evidence_summary": (
                    f"{event.get('provider')} {event.get('event_code')} "
                    f"{event.get('action')} ({event.get('outcome')})"
                ).strip(),
                "timestamp_reliability": reliability,
                "clock_skew_seconds": skew,
                "data_class": event.get("data_class", "synthetic_fixture"),
            }
        )
    fallback = datetime.max.replace(tzinfo=UTC)
    return sorted(
        entries,
        key=lambda entry: (
            entry["occurred_at"] if isinstance(entry["occurred_at"], datetime) else fallback,
            entry["event_id"],
        ),
    )
