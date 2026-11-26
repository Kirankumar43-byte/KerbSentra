from __future__ import annotations

import uuid
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0002_phase4_telemetry"
down_revision: str | None = "0001_phase2_authentication"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_PHASE4_PERMISSION_IDS = (
    "10000000-0000-4000-8000-000000000006",
    "10000000-0000-4000-8000-000000000007",
    "10000000-0000-4000-8000-000000000008",
)


def upgrade() -> None:
    op.create_table(
        "event_sources",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("name", sa.String(length=128), nullable=False),
        sa.Column("source_type", sa.String(length=40), nullable=False),
        sa.Column("data_class", sa.String(length=24), nullable=False),
        sa.Column("enabled", sa.Boolean(), nullable=False, server_default=sa.text("true")),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.CheckConstraint(
            "source_type IN ('windows_event_log', 'sysmon', 'wazuh')",
            name="ck_event_sources_type",
        ),
        sa.CheckConstraint(
            "data_class IN ('lab_live', 'synthetic_fixture', 'demo')",
            name="ck_event_sources_data_class",
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_event_sources_name", "event_sources", ["name"], unique=True)

    op.create_table(
        "raw_events",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("event_source_id", sa.Uuid(), nullable=False),
        sa.Column(
            "received_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.Column("source_timestamp", sa.DateTime(timezone=True), nullable=True),
        sa.Column("payload", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("payload_sha256", sa.String(length=64), nullable=False),
        sa.Column("idempotency_key", sa.String(length=255), nullable=False),
        sa.Column("data_class", sa.String(length=24), nullable=False),
        sa.Column("parse_status", sa.String(length=20), nullable=False),
        sa.CheckConstraint(
            "parse_status IN ('accepted', 'duplicate', 'malformed')",
            name="ck_raw_events_parse_status",
        ),
        sa.CheckConstraint(
            "data_class IN ('lab_live', 'synthetic_fixture', 'demo')",
            name="ck_raw_events_data_class",
        ),
        sa.ForeignKeyConstraint(["event_source_id"], ["event_sources.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("event_source_id", "idempotency_key", name="uq_raw_events_source_key"),
    )
    op.create_index(
        "ix_raw_events_source_received", "raw_events", ["event_source_id", "received_at"]
    )

    op.create_table(
        "normalized_events",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("raw_event_id", sa.Uuid(), nullable=False),
        sa.Column("event_source_id", sa.Uuid(), nullable=False),
        sa.Column("occurred_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column(
            "ingested_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.Column("clock_skew_seconds", sa.Float(), nullable=True),
        sa.Column("provider", sa.String(length=40), nullable=False),
        sa.Column("event_code", sa.String(length=64), nullable=False),
        sa.Column("action", sa.String(length=80), nullable=False),
        sa.Column("outcome", sa.String(length=20), nullable=False),
        sa.Column("identity_name", sa.String(length=256), nullable=True),
        sa.Column("target_identity_name", sa.String(length=256), nullable=True),
        sa.Column("asset_name", sa.String(length=256), nullable=True),
        sa.Column("source_ip", postgresql.INET(), nullable=True),
        sa.Column("session_ref", sa.String(length=256), nullable=True),
        sa.Column("mitre_technique", sa.String(length=64), nullable=True),
        sa.Column("attributes", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("data_class", sa.String(length=24), nullable=False),
        sa.CheckConstraint(
            "outcome IN ('success', 'failure', 'unknown')",
            name="ck_normalized_events_outcome",
        ),
        sa.CheckConstraint(
            "data_class IN ('lab_live', 'synthetic_fixture', 'demo')",
            name="ck_normalized_events_data_class",
        ),
        sa.ForeignKeyConstraint(["event_source_id"], ["event_sources.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["raw_event_id"], ["raw_events.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("raw_event_id"),
    )
    op.create_index("ix_normalized_events_occurred_at", "normalized_events", ["occurred_at"])
    op.create_index(
        "ix_normalized_events_identity_occurred",
        "normalized_events",
        ["identity_name", "occurred_at"],
    )
    op.create_index(
        "ix_normalized_events_asset_occurred",
        "normalized_events",
        ["asset_name", "occurred_at"],
    )
    op.create_index(
        "ix_normalized_events_source_ip_occurred",
        "normalized_events",
        ["source_ip", "occurred_at"],
    )
    op.create_index(
        "ix_normalized_events_code_occurred",
        "normalized_events",
        ["event_code", "occurred_at"],
    )

    op.create_table(
        "telemetry_health",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("event_source_id", sa.Uuid(), nullable=False),
        sa.Column(
            "checked_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.Column("status", sa.String(length=20), nullable=False),
        sa.Column("last_event_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("lag_seconds", sa.Float(), nullable=True),
        sa.Column("clock_skew_seconds", sa.Float(), nullable=True),
        sa.Column("events_received", sa.Integer(), nullable=False),
        sa.Column("detail", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.CheckConstraint(
            "status IN ('active', 'degraded', 'no_data')",
            name="ck_telemetry_health_status",
        ),
        sa.ForeignKeyConstraint(["event_source_id"], ["event_sources.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_telemetry_health_source_checked",
        "telemetry_health",
        ["event_source_id", "checked_at"],
    )

    permissions = [
        (
            uuid.UUID(_PHASE4_PERMISSION_IDS[0]),
            "events.read",
            "Read normalized security events",
        ),
        (
            uuid.UUID(_PHASE4_PERMISSION_IDS[1]),
            "events.raw.read",
            "Read original raw event payloads",
        ),
        (
            uuid.UUID(_PHASE4_PERMISSION_IDS[2]),
            "telemetry.read",
            "Read telemetry intake health and gaps",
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

    admin_roles = (
        "20000000-0000-4000-8000-000000000001",
        "20000000-0000-4000-8000-000000000002",
    )
    op.get_bind().execute(
        sa.text(
            """
            INSERT INTO role_permissions (role_id, permission_id)
            SELECT r.id, p.id
            FROM roles r
            CROSS JOIN permissions p
            WHERE r.id IN :role_ids AND p.id IN :permission_ids
            ON CONFLICT DO NOTHING
            """
        ).bindparams(
            sa.bindparam("role_ids", expanding=True),
            sa.bindparam("permission_ids", expanding=True),
        ),
        {
            "role_ids": [uuid.UUID(value) for value in admin_roles],
            "permission_ids": [uuid.UUID(value) for value in _PHASE4_PERMISSION_IDS],
        },
    )

    analyst_roles = (
        "20000000-0000-4000-8000-000000000003",
        "20000000-0000-4000-8000-000000000004",
    )
    op.get_bind().execute(
        sa.text(
            """
            INSERT INTO role_permissions (role_id, permission_id)
            SELECT r.id, p.id
            FROM roles r
            CROSS JOIN permissions p
            WHERE r.id IN :role_ids
              AND p.name IN ('events.read', 'telemetry.read')
            ON CONFLICT DO NOTHING
            """
        ).bindparams(sa.bindparam("role_ids", expanding=True)),
        {"role_ids": [uuid.UUID(value) for value in analyst_roles]},
    )


def downgrade() -> None:
    op.get_bind().execute(
        sa.text("DELETE FROM role_permissions WHERE permission_id IN :permission_ids").bindparams(
            sa.bindparam("permission_ids", expanding=True)
        ),
        {"permission_ids": [uuid.UUID(value) for value in _PHASE4_PERMISSION_IDS]},
    )
    op.get_bind().execute(
        sa.text("DELETE FROM permissions WHERE id IN :permission_ids").bindparams(
            sa.bindparam("permission_ids", expanding=True)
        ),
        {"permission_ids": [uuid.UUID(value) for value in _PHASE4_PERMISSION_IDS]},
    )
    op.drop_index("ix_telemetry_health_source_checked", table_name="telemetry_health")
    op.drop_table("telemetry_health")
    op.drop_index("ix_normalized_events_code_occurred", table_name="normalized_events")
    op.drop_index("ix_normalized_events_source_ip_occurred", table_name="normalized_events")
    op.drop_index("ix_normalized_events_asset_occurred", table_name="normalized_events")
    op.drop_index("ix_normalized_events_identity_occurred", table_name="normalized_events")
    op.drop_index("ix_normalized_events_occurred_at", table_name="normalized_events")
    op.drop_table("normalized_events")
    op.drop_index("ix_raw_events_source_received", table_name="raw_events")
    op.drop_table("raw_events")
    op.drop_index("ix_event_sources_name", table_name="event_sources")
    op.drop_table("event_sources")
