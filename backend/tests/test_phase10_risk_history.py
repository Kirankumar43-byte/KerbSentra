from __future__ import annotations

import uuid
from datetime import UTC, datetime, timedelta

import pytest

from app.core.db import async_session_factory
from app.models import Identity, IdentityRiskIndicator, IdentityRiskSnapshot
from app.services import analytics as analytics_service


async def _seed_identity_with_history() -> tuple[uuid.UUID, str]:
    async with async_session_factory() as session:
        identity = Identity(
            source="active_directory",
            normalized_name="phase10-risk-user",
            display_name="Phase 10 Risk User",
            kind="user",
            data_class="synthetic_fixture",
            directory_synced=False,
        )
        session.add(identity)
        await session.flush()
        now = datetime.now(UTC)
        snapshots: list[IdentityRiskSnapshot] = []
        for index in (1, 2):
            age_hours = 3 - index
            snapshot = IdentityRiskSnapshot(
                identity_id=identity.id,
                dedupe_key=f"phase10-risk-{index}",
                score=20 * index,
                category="Elevated",
                status="observed",
                sufficiency="limited",
                calculation_version=f"phase7-risk-v{index}",
                config_hash=f"{index}" * 64,
                window_start=now - timedelta(hours=age_hours + 1),
                window_end=now - timedelta(hours=age_hours),
                evidence_count=1,
                data_class="synthetic_fixture",
                calculated_at=now - timedelta(hours=age_hours),
            )
            session.add(snapshot)
            await session.flush()
            session.add(
                IdentityRiskIndicator(
                    snapshot_id=snapshot.id,
                    key="failed_logon_volume",
                    label="Failed logon volume",
                    contribution=10 * index,
                    reason="Stored failed logon volume exceeded the baseline.",
                    evidence=[{"type": "event", "id": str(uuid.uuid4())}],
                    observation_kind="observed",
                )
            )
            snapshots.append(snapshot)
        await session.commit()
        return identity.id, snapshots[1].calculation_version


async def test_risk_history_includes_factors_and_does_not_recompute(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    identity_id, latest_version = await _seed_identity_with_history()

    def _forbidden_recompute(*args: object, **kwargs: object) -> None:
        raise AssertionError("risk score was recomputed during read")

    monkeypatch.setattr(analytics_service, "calculate_risk", _forbidden_recompute)

    async with async_session_factory() as session:
        profile = await analytics_service.risk_profile(session, identity_id)

    assert profile.current_score == 40
    assert profile.calculation_version == latest_version
    assert len(profile.history) == 2
    assert all(item.calculation_version and item.config_hash for item in profile.history)
    assert all(item.indicators for item in profile.history)
    assert all(
        indicator.evidence and indicator.reason and indicator.contribution >= 0
        for item in profile.history
        for indicator in item.indicators
    )
