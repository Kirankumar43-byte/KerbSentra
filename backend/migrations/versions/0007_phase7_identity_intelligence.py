from __future__ import annotations

import uuid

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "0007_phase7_identity_intel"
down_revision = "0006_phase6_integrations"
branch_labels = None
depends_on = None

_PERMISSION_IDS = (
    "50000000-0000-4000-8000-000000000001",
    "50000000-0000-4000-8000-000000000002",
)
_ADMIN_ROLE_IDS = (
    "20000000-0000-4000-8000-000000000001",
    "20000000-0000-4000-8000-000000000002",
)
_READER_ROLE_IDS = (
    "20000000-0000-4000-8000-000000000003",
    "20000000-0000-4000-8000-000000000004",
)
_ALL_ROLE_IDS = _ADMIN_ROLE_IDS + _READER_ROLE_IDS
_JSONB = postgresql.JSONB(astext_type=sa.Text())


def _now() -> sa.Column:
    return sa.Column(
        "created_at",
        sa.DateTime(timezone=True),
        nullable=False,
        server_default=sa.text("now()"),
    )


def upgrade() -> None:
    op.create_table(
        "identity_risk_snapshots",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("identity_id", sa.Uuid(), nullable=False),
        sa.Column("dedupe_key", sa.String(length=255), nullable=False),
        sa.Column("score", sa.Integer(), nullable=False),
        sa.Column("category", sa.String(length=20), nullable=False),
        sa.Column("status", sa.String(length=24), nullable=False),
        sa.Column("sufficiency", sa.String(length=20), nullable=False),
        sa.Column("calculation_version", sa.String(length=40), nullable=False),
        sa.Column("config_hash", sa.String(length=64), nullable=False),
        sa.Column("window_start", sa.DateTime(timezone=True), nullable=True),
        sa.Column("window_end", sa.DateTime(timezone=True), nullable=True),
        sa.Column("evidence_count", sa.Integer(), nullable=False),
        sa.Column("data_class", sa.String(length=24), nullable=False),
        sa.Column(
            "calculated_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.CheckConstraint(
            "status IN ('observed', 'potential', 'unknown', 'insufficient_telemetry')",
            name="ck_identity_risk_snapshots_status",
        ),
        sa.CheckConstraint(
            "sufficiency IN ('insufficient', 'limited', 'moderate', 'strong')",
            name="ck_identity_risk_snapshots_sufficiency",
        ),
        sa.CheckConstraint("score >= 0 AND score <= 100", name="ck_identity_risk_snapshots_score"),
        sa.CheckConstraint(
            "data_class IN ('lab_live', 'synthetic_fixture', 'demo')",
            name="ck_identity_risk_snapshots_data_class",
        ),
        sa.ForeignKeyConstraint(["identity_id"], ["identities.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("dedupe_key", name="uq_identity_risk_snapshots_dedupe"),
    )
    op.create_index(
        "ix_identity_risk_snapshots_identity_calc",
        "identity_risk_snapshots",
        ["identity_id", "calculated_at"],
        unique=False,
    )
    op.create_index(
        "ix_identity_risk_snapshots_category_calc",
        "identity_risk_snapshots",
        ["category", "calculated_at"],
        unique=False,
    )

    op.create_table(
        "identity_risk_indicators",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("snapshot_id", sa.Uuid(), nullable=False),
        sa.Column("key", sa.String(length=64), nullable=False),
        sa.Column("label", sa.String(length=120), nullable=False),
        sa.Column("contribution", sa.Integer(), nullable=False),
        sa.Column("reason", sa.Text(), nullable=False),
        sa.Column("evidence", _JSONB, nullable=False),
        sa.Column("observation_kind", sa.String(length=20), nullable=False),
        sa.ForeignKeyConstraint(
            ["snapshot_id"], ["identity_risk_snapshots.id"], ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("snapshot_id", "key", name="uq_identity_risk_indicators_snapshot_key"),
    )
    op.create_index(
        "ix_identity_risk_indicators_snapshot",
        "identity_risk_indicators",
        ["snapshot_id"],
        unique=False,
    )

    op.create_table(
        "correlations",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("dedupe_key", sa.String(length=255), nullable=False),
        sa.Column("rule_id", sa.String(length=64), nullable=False),
        sa.Column("rule_version", sa.String(length=20), nullable=False),
        sa.Column("basis", sa.String(length=20), nullable=False),
        sa.Column("strength", sa.String(length=20), nullable=False),
        sa.Column("identity_id", sa.Uuid(), nullable=True),
        sa.Column("target_identity_id", sa.Uuid(), nullable=True),
        sa.Column("asset_id", sa.Uuid(), nullable=True),
        sa.Column("window_start", sa.DateTime(timezone=True), nullable=False),
        sa.Column("window_end", sa.DateTime(timezone=True), nullable=False),
        sa.Column("identifiers", _JSONB, nullable=False),
        sa.Column("summary", sa.Text(), nullable=False),
        sa.Column("evidence_count", sa.Integer(), nullable=False),
        sa.Column("data_class", sa.String(length=24), nullable=False),
        _now(),
        sa.CheckConstraint("basis IN ('observed', 'inferred')", name="ck_correlations_basis"),
        sa.CheckConstraint(
            "strength IN ('low', 'moderate', 'high')", name="ck_correlations_strength"
        ),
        sa.CheckConstraint(
            "data_class IN ('lab_live', 'synthetic_fixture', 'demo')",
            name="ck_correlations_data_class",
        ),
        sa.ForeignKeyConstraint(["identity_id"], ["identities.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["target_identity_id"], ["identities.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["asset_id"], ["assets.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("dedupe_key", name="uq_correlations_dedupe"),
    )
    op.create_index(
        "ix_correlations_identity_created",
        "correlations",
        ["identity_id", "created_at"],
        unique=False,
    )
    op.create_index(
        "ix_correlations_asset_created", "correlations", ["asset_id", "created_at"], unique=False
    )
    op.create_index(
        "ix_correlations_window", "correlations", ["window_start", "window_end"], unique=False
    )

    op.create_table(
        "correlation_evidence",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("correlation_id", sa.Uuid(), nullable=False),
        sa.Column("record_type", sa.String(length=24), nullable=False),
        sa.Column("record_id", sa.Uuid(), nullable=False),
        sa.Column("role", sa.String(length=40), nullable=False),
        sa.Column("summary", _JSONB, nullable=False),
        sa.CheckConstraint(
            "record_type IN ('event', 'alert', 'identity', 'asset', 'privilege_observation')",
            name="ck_correlation_evidence_record_type",
        ),
        sa.ForeignKeyConstraint(["correlation_id"], ["correlations.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "correlation_id", "record_type", "record_id", name="uq_correlation_evidence_record"
        ),
    )
    op.create_index(
        "ix_correlation_evidence_record",
        "correlation_evidence",
        ["record_type", "record_id"],
        unique=False,
    )

    op.create_table(
        "identity_privilege_observations",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("identity_id", sa.Uuid(), nullable=False),
        sa.Column("target_identity_id", sa.Uuid(), nullable=True),
        sa.Column("observation_type", sa.String(length=32), nullable=False),
        sa.Column("source_type", sa.String(length=16), nullable=False),
        sa.Column("source_id", sa.Uuid(), nullable=False),
        sa.Column("observed_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("detail", _JSONB, nullable=False),
        sa.Column("data_class", sa.String(length=24), nullable=False),
        _now(),
        sa.CheckConstraint(
            "observation_type IN ('privilege_change', 'group_membership', 'privilege_context')",
            name="ck_identity_privilege_observations_type",
        ),
        sa.CheckConstraint(
            "source_type IN ('event', 'alert')", name="ck_identity_privilege_source"
        ),
        sa.CheckConstraint(
            "data_class IN ('lab_live', 'synthetic_fixture', 'demo')",
            name="ck_identity_privilege_data_class",
        ),
        sa.ForeignKeyConstraint(["identity_id"], ["identities.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["target_identity_id"], ["identities.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "source_type", "source_id", "observation_type", name="uq_identity_privilege_source"
        ),
    )
    op.create_index(
        "ix_identity_privilege_identity_observed",
        "identity_privilege_observations",
        ["identity_id", "observed_at"],
        unique=False,
    )

    op.create_table(
        "identity_baselines",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("identity_id", sa.Uuid(), nullable=False),
        sa.Column("feature", sa.String(length=64), nullable=False),
        sa.Column("method", sa.String(length=64), nullable=False),
        sa.Column("method_version", sa.String(length=40), nullable=False),
        sa.Column("baseline_start", sa.DateTime(timezone=True), nullable=False),
        sa.Column("baseline_end", sa.DateTime(timezone=True), nullable=False),
        sa.Column("sample_size", sa.Integer(), nullable=False),
        sa.Column("parameters", _JSONB, nullable=False),
        sa.Column("sufficiency", sa.String(length=20), nullable=False),
        sa.Column("data_class", sa.String(length=24), nullable=False),
        sa.Column(
            "built_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.CheckConstraint(
            "sufficiency IN ('insufficient', 'sufficient')",
            name="ck_identity_baselines_sufficiency",
        ),
        sa.CheckConstraint(
            "data_class IN ('lab_live', 'synthetic_fixture', 'demo')",
            name="ck_identity_baselines_data_class",
        ),
        sa.ForeignKeyConstraint(["identity_id"], ["identities.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "identity_id",
            "feature",
            "method_version",
            "baseline_start",
            "baseline_end",
            name="uq_identity_baselines_window",
        ),
    )
    op.create_index(
        "ix_identity_baselines_identity_built",
        "identity_baselines",
        ["identity_id", "built_at"],
        unique=False,
    )

    op.create_table(
        "identity_anomalies",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("identity_id", sa.Uuid(), nullable=False),
        sa.Column("baseline_id", sa.Uuid(), nullable=True),
        sa.Column("feature", sa.String(length=64), nullable=False),
        sa.Column("method", sa.String(length=64), nullable=False),
        sa.Column("method_version", sa.String(length=40), nullable=False),
        sa.Column("analysis_start", sa.DateTime(timezone=True), nullable=False),
        sa.Column("analysis_end", sa.DateTime(timezone=True), nullable=False),
        sa.Column("observed", _JSONB, nullable=False),
        sa.Column("comparison", _JSONB, nullable=False),
        sa.Column("reason", sa.Text(), nullable=False),
        sa.Column("sufficiency", sa.String(length=20), nullable=False),
        sa.Column("evidence", _JSONB, nullable=False),
        sa.Column("data_class", sa.String(length=24), nullable=False),
        sa.Column(
            "detected_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.CheckConstraint(
            "sufficiency IN ('insufficient', 'sufficient')",
            name="ck_identity_anomalies_sufficiency",
        ),
        sa.CheckConstraint(
            "data_class IN ('lab_live', 'synthetic_fixture', 'demo')",
            name="ck_identity_anomalies_data_class",
        ),
        sa.ForeignKeyConstraint(["identity_id"], ["identities.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["baseline_id"], ["identity_baselines.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "identity_id",
            "feature",
            "method_version",
            "analysis_start",
            "analysis_end",
            name="uq_identity_anomalies_window",
        ),
    )
    op.create_index(
        "ix_identity_anomalies_identity_detected",
        "identity_anomalies",
        ["identity_id", "detected_at"],
        unique=False,
    )

    permissions = [
        (
            uuid.UUID(_PERMISSION_IDS[0]),
            "graph.read",
            "Read evidence-backed correlation graphs",
        ),
        (
            uuid.UUID(_PERMISSION_IDS[1]),
            "analytics.replay",
            "Recalculate identity risk and replay correlations",
        ),
    ]
    op.bulk_insert(
        sa.table(
            "permissions",
            sa.column("id", sa.Uuid()),
            sa.column("name", sa.String()),
            sa.column("description", sa.String()),
        ),
        [
            {"id": identifier, "name": name, "description": description}
            for identifier, name, description in permissions
        ],
    )
    op.get_bind().execute(
        sa.text(
            """
            INSERT INTO role_permissions (role_id, permission_id)
            SELECT r.id, p.id
            FROM roles r
            CROSS JOIN permissions p
            WHERE r.id IN :role_ids AND p.id = :permission_id
            ON CONFLICT DO NOTHING
            """
        ).bindparams(sa.bindparam("role_ids", expanding=True)),
        {
            "role_ids": [uuid.UUID(value) for value in _ALL_ROLE_IDS],
            "permission_id": uuid.UUID(_PERMISSION_IDS[0]),
        },
    )
    op.get_bind().execute(
        sa.text(
            """
            INSERT INTO role_permissions (role_id, permission_id)
            SELECT r.id, p.id
            FROM roles r
            CROSS JOIN permissions p
            WHERE r.id IN :role_ids AND p.id = :permission_id
            ON CONFLICT DO NOTHING
            """
        ).bindparams(sa.bindparam("role_ids", expanding=True)),
        {
            "role_ids": [uuid.UUID(value) for value in _ADMIN_ROLE_IDS],
            "permission_id": uuid.UUID(_PERMISSION_IDS[1]),
        },
    )


def downgrade() -> None:
    op.get_bind().execute(
        sa.text("DELETE FROM role_permissions WHERE permission_id IN :permission_ids").bindparams(
            sa.bindparam("permission_ids", expanding=True)
        ),
        {"permission_ids": [uuid.UUID(value) for value in _PERMISSION_IDS]},
    )
    op.get_bind().execute(
        sa.text("DELETE FROM permissions WHERE id IN :permission_ids").bindparams(
            sa.bindparam("permission_ids", expanding=True)
        ),
        {"permission_ids": [uuid.UUID(value) for value in _PERMISSION_IDS]},
    )
    op.drop_index("ix_identity_anomalies_identity_detected", table_name="identity_anomalies")
    op.drop_table("identity_anomalies")
    op.drop_index("ix_identity_baselines_identity_built", table_name="identity_baselines")
    op.drop_table("identity_baselines")
    op.drop_index(
        "ix_identity_privilege_identity_observed", table_name="identity_privilege_observations"
    )
    op.drop_table("identity_privilege_observations")
    op.drop_index("ix_correlation_evidence_record", table_name="correlation_evidence")
    op.drop_table("correlation_evidence")
    op.drop_index("ix_correlations_window", table_name="correlations")
    op.drop_index("ix_correlations_asset_created", table_name="correlations")
    op.drop_index("ix_correlations_identity_created", table_name="correlations")
    op.drop_table("correlations")
    op.drop_index("ix_identity_risk_indicators_snapshot", table_name="identity_risk_indicators")
    op.drop_table("identity_risk_indicators")
    op.drop_index("ix_identity_risk_snapshots_category_calc", table_name="identity_risk_snapshots")
    op.drop_index("ix_identity_risk_snapshots_identity_calc", table_name="identity_risk_snapshots")
    op.drop_table("identity_risk_snapshots")
