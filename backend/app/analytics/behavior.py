from __future__ import annotations

import statistics
from datetime import UTC, datetime, timedelta
from typing import Any

from app.analytics.config import AnalyticsConfig

BEHAVIOR_METHOD = "daily_count_mean_plus_two_sigma"
BEHAVIOR_VERSION = "phase7-behavior-v1"


def _day_start(value: datetime) -> datetime:
    return value.astimezone(UTC).replace(hour=0, minute=0, second=0, microsecond=0)


def _data_class(events: list[dict[str, Any]]) -> str:
    classes = {str(event.get("data_class", "synthetic_fixture")) for event in events}
    if "lab_live" in classes:
        return "lab_live"
    if classes == {"demo"}:
        return "demo"
    return "synthetic_fixture"


def build_behavior(
    identity_id: str,
    events: list[dict[str, Any]],
    config: AnalyticsConfig,
    now: datetime,
    feature: str = "event_count",
) -> tuple[dict[str, Any], dict[str, Any] | None]:
    analysis_start = _day_start(now) - timedelta(days=config.baseline_analysis_days)
    baseline_start = analysis_start - timedelta(days=config.baseline_period_days)
    baseline_counts: dict[datetime, int] = {}
    analysis_events: list[dict[str, Any]] = []
    for event in events:
        occurred_at = event.get("occurred_at")
        if not isinstance(occurred_at, datetime):
            continue
        day = _day_start(occurred_at)
        if baseline_start <= occurred_at < analysis_start:
            baseline_counts[day] = baseline_counts.get(day, 0) + 1
        elif analysis_start <= occurred_at <= now:
            analysis_events.append(event)

    sample_size = len(baseline_counts)
    values = [
        baseline_counts.get(baseline_start + timedelta(days=index), 0)
        for index in range(config.baseline_period_days)
    ]
    mean = statistics.fmean(values)
    deviation = statistics.pstdev(values) if len(values) > 1 else 0.0
    threshold = max(2 * mean, mean + config.baseline_deviation_multiplier * deviation)
    sufficient = sample_size >= config.baseline_min_samples
    parameters = {
        "mean": round(mean, 4),
        "population_standard_deviation": round(deviation, 4),
        "threshold": round(threshold, 4),
        "minimum_sample_size": config.baseline_min_samples,
        "zero_filled_days": True,
    }
    baseline = {
        "identity_id": identity_id,
        "feature": feature,
        "method": BEHAVIOR_METHOD,
        "method_version": BEHAVIOR_VERSION,
        "baseline_start": baseline_start,
        "baseline_end": analysis_start,
        "sample_size": sample_size,
        "parameters": parameters,
        "sufficiency": "sufficient" if sufficient else "insufficient",
        "data_class": _data_class(events),
    }

    observed_value = len(analysis_events)
    observed = {
        "identity_id": identity_id,
        "feature": feature,
        "method": BEHAVIOR_METHOD,
        "method_version": BEHAVIOR_VERSION,
        "analysis_start": analysis_start,
        "analysis_end": now,
        "observed": {"value": observed_value, "unit": "events"},
        "comparison": parameters,
        "reason": "insufficient baseline sample size",
        "sufficiency": "insufficient",
        "evidence": [
            {"type": "event", "id": str(event.get("id"))}
            for event in analysis_events
            if event.get("id")
        ],
        "data_class": _data_class(events),
        "result_type": "statistical",
    }
    if not sufficient:
        return baseline, None

    anomalous = observed_value >= max(3, threshold)
    observed["sufficiency"] = "sufficient"
    if anomalous:
        observed["reason"] = (
            f"analysis-day count {observed_value} exceeded deterministic baseline threshold "
            f"{threshold:.2f} from {sample_size} daily samples"
        )
        return baseline, observed
    observed["reason"] = (
        f"analysis-day count {observed_value} did not exceed threshold {threshold:.2f}"
    )
    return baseline, None
