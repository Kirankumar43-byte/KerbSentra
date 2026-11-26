from __future__ import annotations

from sqlalchemy import text

from app.core.db import async_session_factory


async def test_phase_nine_schema_and_seed_data() -> None:
    async with async_session_factory() as session:
        tables = set(
            (
                await session.execute(
                    text(
                        "SELECT tablename FROM pg_tables "
                        "WHERE schemaname = 'public' ORDER BY tablename"
                    )
                )
            ).scalars()
        )
        version = (
            await session.execute(text("SELECT version_num FROM alembic_version"))
        ).scalar_one()
        counts = (
            await session.execute(
                text(
                    "SELECT (SELECT count(*) FROM roles), "
                    "(SELECT count(*) FROM permissions), "
                    "(SELECT count(*) FROM role_permissions), "
                    "(SELECT count(*) FROM detection_rules), "
                    "(SELECT count(*) FROM detection_versions), "
                    "(SELECT count(*) FROM detection_tests)"
                )
            )
        ).one()
        unique_constraints = set(
            (
                await session.execute(
                    text(
                        "SELECT conname FROM pg_constraint "
                        "WHERE contype = 'u' AND conname IN ("
                        "'uq_user_roles_user_role', 'uq_role_permissions_role_permission')"
                    )
                )
            ).scalars()
        )

    assert tables == {
        "alembic_version",
        "alert_evidence",
        "alert_feedback",
        "alert_notes",
        "alerts",
        "assets",
        "audit_logs",
        "detection_evaluations",
        "detection_rules",
        "correlation_evidence",
        "correlations",
        "detection_feedback_reviews",
        "detection_tests",
        "detection_versions",
        "event_sources",
        "evidence",
        "evidence_custody",
        "identities",
        "identity_anomalies",
        "identity_baselines",
        "identity_privilege_observations",
        "identity_risk_indicators",
        "identity_risk_snapshots",
        "incident_events",
        "incident_notes",
        "incidents",
        "integration_statuses",
        "investigation_quality_reviews",
        "investigation_runs",
        "lab_authorizations",
        "mfa_credentials",
        "mfa_recovery_codes",
        "model_configurations",
        "normalized_events",
        "permissions",
        "playbooks",
        "raw_events",
        "response_approvals",
        "response_executions",
        "role_permissions",
        "roles",
        "sessions",
        "telemetry_health",
        "threat_enrichments",
        "threat_indicators",
        "user_roles",
        "users",
    }
    assert version == "0011_phase11_security_hardening"
    assert tuple(counts) == (4, 34, 99, 12, 12, 31)
    assert unique_constraints == {
        "uq_user_roles_user_role",
        "uq_role_permissions_role_permission",
    }


async def test_audit_actor_type_constraint_exists() -> None:
    async with async_session_factory() as session:
        constraint = (
            await session.execute(
                text("SELECT conname FROM pg_constraint WHERE conname = 'ck_audit_logs_actor_type'")
            )
        ).scalar_one_or_none()
    assert constraint == "ck_audit_logs_actor_type"
