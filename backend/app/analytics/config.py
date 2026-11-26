from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass

from app.core.config import Settings


@dataclass(frozen=True)
class AnalyticsConfig:
    risk_weights: dict[str, int]
    risk_thresholds: dict[str, int]
    risk_window_hours: int
    risk_recent_alert_hours: int
    risk_min_auth_failures: int
    risk_dormant_days: int
    privileged_tiers: frozenset[str]
    analytics_max_events: int
    analytics_max_alerts: int
    analytics_lookback_hours: int
    correlation_window_minutes: int
    correlation_auth_failure_window_minutes: int
    baseline_period_days: int
    baseline_analysis_days: int
    baseline_min_samples: int
    baseline_deviation_multiplier: float

    @classmethod
    def from_settings(cls, settings: Settings) -> AnalyticsConfig:
        return cls(
            risk_weights={
                "auth_failures": settings.risk_auth_failure_weight,
                "success_after_failures": settings.risk_success_after_failures_weight,
                "multiple_alerts": settings.risk_multiple_alerts_weight,
                "high_severity_alert": settings.risk_high_severity_alert_weight,
                "privileged_identity": settings.risk_privileged_identity_weight,
                "privilege_change": settings.risk_privilege_change_weight,
                "account_creation": settings.risk_account_creation_weight,
                "multi_endpoint": settings.risk_multi_endpoint_weight,
                "suspicious_powershell": settings.risk_suspicious_powershell_weight,
                "kerberos_suspicious": settings.risk_kerberos_weight,
                "correlated_evidence": settings.risk_correlated_evidence_weight,
                "dormant_activity": settings.risk_dormant_activity_weight,
            },
            risk_thresholds={
                "guarded": settings.risk_guarded_threshold,
                "elevated": settings.risk_elevated_threshold,
                "high": settings.risk_high_threshold,
                "critical": settings.risk_critical_threshold,
            },
            risk_window_hours=settings.risk_window_hours,
            risk_recent_alert_hours=settings.risk_recent_alert_hours,
            risk_min_auth_failures=settings.risk_min_auth_failures,
            risk_dormant_days=settings.risk_dormant_days,
            privileged_tiers=frozenset(
                value.strip().lower()
                for value in settings.risk_privileged_tiers.split(",")
                if value.strip()
            ),
            analytics_max_events=settings.analytics_max_events,
            analytics_max_alerts=settings.analytics_max_alerts,
            analytics_lookback_hours=settings.analytics_lookback_hours,
            correlation_window_minutes=settings.correlation_window_minutes,
            correlation_auth_failure_window_minutes=(
                settings.correlation_auth_failure_window_minutes
            ),
            baseline_period_days=settings.baseline_period_days,
            baseline_analysis_days=settings.baseline_analysis_days,
            baseline_min_samples=settings.baseline_min_samples,
            baseline_deviation_multiplier=settings.baseline_deviation_multiplier,
        )

    @property
    def config_hash(self) -> str:
        payload = {
            "weights": self.risk_weights,
            "thresholds": self.risk_thresholds,
            "risk_window_hours": self.risk_window_hours,
            "risk_recent_alert_hours": self.risk_recent_alert_hours,
            "risk_min_auth_failures": self.risk_min_auth_failures,
            "risk_dormant_days": self.risk_dormant_days,
            "privileged_tiers": sorted(self.privileged_tiers),
            "correlation_window_minutes": self.correlation_window_minutes,
            "correlation_auth_failure_window_minutes": (
                self.correlation_auth_failure_window_minutes
            ),
            "baseline_period_days": self.baseline_period_days,
            "baseline_analysis_days": self.baseline_analysis_days,
            "baseline_min_samples": self.baseline_min_samples,
            "baseline_deviation_multiplier": self.baseline_deviation_multiplier,
        }
        encoded = json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8")
        return hashlib.sha256(encoded).hexdigest()
