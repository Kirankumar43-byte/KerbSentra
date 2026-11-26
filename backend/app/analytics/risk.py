from __future__ import annotations

from datetime import datetime, timedelta
from typing import Any, cast

from app.analytics.config import AnalyticsConfig

RISK_CALCULATION_VERSION = "phase7-risk-v1"

Indicator = dict[str, Any]
RiskResult = dict[str, Any]


def _event_time(event: dict[str, Any]) -> datetime | None:
    value = event.get("occurred_at")
    return value if isinstance(value, datetime) else None


def _in_window(value: datetime | None, start: datetime, end: datetime) -> bool:
    return value is not None and start <= value <= end


def _text(value: Any) -> str:
    return str(value or "").lower()


def _reference(kind: str, identifier: Any) -> dict[str, str]:
    return {"type": kind, "id": str(identifier)}


def _is_auth_failure(event: dict[str, Any]) -> bool:
    action = _text(event.get("action"))
    code = _text(event.get("event_code"))
    return _text(event.get("outcome")) == "failure" and (
        "logon" in action or "auth" in action or code in {"4625", "1002"}
    )


def _is_auth_success(event: dict[str, Any]) -> bool:
    action = _text(event.get("action"))
    code = _text(event.get("event_code"))
    return _text(event.get("outcome")) == "success" and (
        "logon" in action or "auth" in action or code in {"4624", "1001"}
    )


def _is_account_creation(event: dict[str, Any]) -> bool:
    action = _text(event.get("action"))
    code = _text(event.get("event_code"))
    return event.get("target_identity_id") is not None and (
        "create" in action or "add" in action or code in {"4720", "1007"}
    )


def _is_powershell(event: dict[str, Any]) -> bool:
    attributes = event.get("attributes")
    attribute_text = (
        _text(attributes)
        if not isinstance(attributes, dict)
        else _text(
            " ".join(
                str(value)
                for value in cast(dict[str, Any], attributes).values()
                if value is not None
            )
        )
    )
    action = _text(event.get("action"))
    return (
        "powershell" in action
        or "powershell" in attribute_text
        or "1059" in _text(event.get("mitre_technique"))
    )


def _is_kerberos(event: dict[str, Any]) -> bool:
    code = _text(event.get("event_code"))
    action = _text(event.get("action"))
    return code in {"4768", "4769", "4771"} or "kerberos" in action


def _is_suspicious(event: dict[str, Any]) -> bool:
    return (
        _is_auth_failure(event)
        or _is_account_creation(event)
        or _is_powershell(event)
        or _is_kerberos(event)
    )


def _category(score: int, thresholds: dict[str, int]) -> str:
    if score >= thresholds["critical"]:
        return "Critical"
    if score >= thresholds["high"]:
        return "High"
    if score >= thresholds["elevated"]:
        return "Elevated"
    if score >= thresholds["guarded"]:
        return "Guarded"
    return "Low"


def calculate_risk(
    identity: dict[str, Any],
    events: list[dict[str, Any]],
    alerts: list[dict[str, Any]],
    correlations: list[dict[str, Any]],
    privilege_observations: list[dict[str, Any]],
    config: AnalyticsConfig,
    now: datetime,
) -> RiskResult:
    window_start = now - timedelta(hours=config.risk_window_hours)
    alert_start = now - timedelta(hours=config.risk_recent_alert_hours)
    windowed_events = [
        event for event in events if _in_window(_event_time(event), window_start, now)
    ]
    windowed_alerts = [
        alert for alert in alerts if _in_window(_event_time(alert), alert_start, now)
    ]
    indicators: list[Indicator] = []
    consumed_events: set[str] = set()
    consumed_alerts: set[str] = set()

    def add_event_indicator(
        key: str,
        label: str,
        candidates: list[dict[str, Any]],
        reason: str,
        observation_kind: str = "observed",
    ) -> None:
        evidence: list[dict[str, str]] = []
        for event in candidates:
            identifier = str(event.get("id", ""))
            if not identifier or identifier in consumed_events:
                continue
            evidence.append(_reference("event", identifier))
            consumed_events.add(identifier)
        if evidence:
            indicators.append(
                {
                    "key": key,
                    "label": label,
                    "contribution": config.risk_weights[key],
                    "reason": reason,
                    "evidence": evidence,
                    "observation_kind": observation_kind,
                }
            )

    failures = [event for event in windowed_events if _is_auth_failure(event)]
    successes = [event for event in windowed_events if _is_auth_success(event)]
    if len(failures) >= config.risk_min_auth_failures:
        add_event_indicator(
            "auth_failures",
            "Repeated authentication failures",
            failures,
            f"{len(failures)} failures within {config.risk_window_hours} hours",
        )
        last_failure_time = max(_event_time(event) or window_start for event in failures)
        following = [
            event for event in successes if (_event_time(event) or window_start) > last_failure_time
        ]
        if following:
            add_event_indicator(
                "success_after_failures",
                "Successful authentication after failures",
                [following[0]],
                "success occurred after the latest repeated failure",
            )

    alert_ids = [str(alert.get("id", "")) for alert in windowed_alerts if alert.get("id")]
    unique_alert_ids = list(dict.fromkeys(alert_ids))
    if len(unique_alert_ids) >= 2:
        new_alert_ids = [value for value in unique_alert_ids if value not in consumed_alerts]
        if new_alert_ids:
            consumed_alerts.update(new_alert_ids)
            indicators.append(
                {
                    "key": "multiple_alerts",
                    "label": "Multiple alerts associated with identity",
                    "contribution": config.risk_weights["multiple_alerts"],
                    "reason": f"{len(unique_alert_ids)} alerts in the observation window",
                    "evidence": [_reference("alert", value) for value in new_alert_ids],
                    "observation_kind": "observed",
                }
            )

    high_alerts = [
        alert for alert in windowed_alerts if _text(alert.get("severity")) in {"high", "critical"}
    ]
    high_ids = [
        str(alert.get("id", ""))
        for alert in high_alerts
        if alert.get("id") and str(alert.get("id")) not in consumed_alerts
    ]
    if high_ids:
        consumed_alerts.update(high_ids)
        indicators.append(
            {
                "key": "high_severity_alert",
                "label": "Recent high-severity alert",
                "contribution": config.risk_weights["high_severity_alert"],
                "reason": "high or critical alert severity recorded by a deterministic rule",
                "evidence": [_reference("alert", value) for value in high_ids],
                "observation_kind": "observed",
            }
        )

    privilege_tier = _text(identity.get("privilege_tier"))
    if privilege_tier in config.privileged_tiers or identity.get("kind") == "privileged_user":
        indicators.append(
            {
                "key": "privileged_identity",
                "label": "Privileged identity classification",
                "contribution": config.risk_weights["privileged_identity"],
                "reason": "privileged status recorded in identity inventory",
                "evidence": [_reference("identity", identity.get("id"))],
                "observation_kind": "potential",
            }
        )

    observed_privileges = [
        value
        for value in privilege_observations
        if value.get("observation_type") in {"privilege_change", "group_membership"}
    ]
    if observed_privileges:
        indicators.append(
            {
                "key": "privilege_change",
                "label": "Privilege change observation",
                "contribution": config.risk_weights["privilege_change"],
                "reason": "privilege or group-membership change recorded from source evidence",
                "evidence": [
                    _reference("privilege_observation", value.get("id"))
                    for value in observed_privileges
                ],
                "observation_kind": "observed",
            }
        )

    add_event_indicator(
        "account_creation",
        "Account creation association",
        [event for event in windowed_events if _is_account_creation(event)],
        "account creation or group-add activity linked to this identity",
    )
    add_event_indicator(
        "suspicious_powershell",
        "Suspicious PowerShell-related event",
        [event for event in windowed_events if _is_powershell(event)],
        "PowerShell execution indicator recorded in normalized event attributes",
    )
    add_event_indicator(
        "kerberos_suspicious",
        "Kerberos-related suspicious event",
        [event for event in windowed_events if _is_kerberos(event)],
        "Kerberos event code or action recorded by the normalizer",
    )

    assets: dict[str, dict[str, Any]] = {}
    for event in windowed_events:
        asset_identifier = event.get("asset_id")
        if asset_identifier is None or not _is_suspicious(event):
            continue
        key = str(asset_identifier)
        if key not in assets:
            assets[key] = event
    if len(assets) >= 2:
        add_event_indicator(
            "multi_endpoint",
            "Multiple endpoints associated with suspicious activity",
            list(assets.values()),
            f"{len(assets)} distinct assets linked to suspicious identity activity",
        )

    correlation_refs = [
        value for value in correlations if value.get("basis") == "observed" and value.get("id")
    ]
    if correlation_refs:
        indicators.append(
            {
                "key": "correlated_evidence",
                "label": "Correlated detection evidence",
                "contribution": config.risk_weights["correlated_evidence"],
                "reason": "observed correlations reference this identity",
                "evidence": [
                    _reference("correlation", value.get("id")) for value in correlation_refs
                ],
                "observation_kind": "observed",
            }
        )

    last_logon = identity.get("last_logon_at")
    if isinstance(last_logon, datetime):
        dormant_cutoff = now - timedelta(days=config.risk_dormant_days)
        if last_logon < dormant_cutoff and windowed_events:
            add_event_indicator(
                "dormant_activity",
                "Activity after dormant period",
                windowed_events[:3],
                "activity observed after a documented dormant interval",
            )

    score = min(100, sum(int(indicator["contribution"]) for indicator in indicators))
    evidence_count = sum(len(indicator["evidence"]) for indicator in indicators)
    observed = any(indicator["observation_kind"] == "observed" for indicator in indicators)
    potential = any(indicator["observation_kind"] == "potential" for indicator in indicators)
    unknown_activity = any(_text(event.get("outcome")) == "unknown" for event in windowed_events)
    if observed:
        status = "observed"
    elif potential:
        status = "potential"
    elif unknown_activity:
        status = "unknown"
    else:
        status = "insufficient_telemetry"

    if evidence_count >= 15 or len(indicators) >= 6:
        sufficiency = "strong"
    elif evidence_count >= 6 or len(indicators) >= 3:
        sufficiency = "moderate"
    elif evidence_count >= 1:
        sufficiency = "limited"
    else:
        sufficiency = "insufficient"

    return {
        "score": score,
        "category": _category(score, config.risk_thresholds),
        "status": status,
        "sufficiency": sufficiency,
        "calculation_version": RISK_CALCULATION_VERSION,
        "config_hash": config.config_hash,
        "window_start": window_start,
        "window_end": now,
        "evidence_count": evidence_count,
        "indicators": indicators,
    }
