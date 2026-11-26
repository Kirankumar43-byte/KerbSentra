from __future__ import annotations

from typing import Any

from app.analytics.config import AnalyticsConfig

PRIVILEGE_METHOD_VERSION = "phase7-privilege-v1"


def _evidence(kind: str, identifier: Any) -> dict[str, str]:
    return {"type": kind, "id": str(identifier)}


def analyze_privilege_exposure(
    identity: dict[str, Any],
    events: list[dict[str, Any]],
    alerts: list[dict[str, Any]],
    privilege_observations: list[dict[str, Any]],
    risk_snapshot: dict[str, Any] | None,
    config: AnalyticsConfig,
) -> dict[str, Any]:
    tier = str(identity.get("privilege_tier") or "").strip().lower()
    verified = tier in config.privileged_tiers or identity.get("kind") == "privileged_user"
    status = "verified" if verified else "unknown"
    basis: list[dict[str, str]] = []
    if verified:
        basis.append(_evidence("identity", identity.get("id")))
    basis.extend(
        _evidence("privilege_observation", value.get("id"))
        for value in privilege_observations
        if value.get("id")
    )
    assets = sorted(
        {str(event.get("asset_id")) for event in events if event.get("asset_id") is not None}
    )
    return {
        "method_version": PRIVILEGE_METHOD_VERSION,
        "identity_id": str(identity.get("id")),
        "identity_name": identity.get("display_name") or identity.get("normalized_name"),
        "privilege_status": status,
        "privilege_basis": basis,
        "privilege_tier": tier or None,
        "assessment": (
            "privileged status recorded in identity inventory"
            if verified
            else "privileged status cannot be verified from stored records"
        ),
        "related_asset_ids": assets,
        "related_event_ids": [str(event.get("id")) for event in events if event.get("id")],
        "related_alert_ids": [str(alert.get("id")) for alert in alerts if alert.get("id")],
        "risk_score": risk_snapshot.get("score") if risk_snapshot else None,
        "risk_category": risk_snapshot.get("category") if risk_snapshot else None,
        "data_class": identity.get("data_class", "synthetic_fixture"),
    }
