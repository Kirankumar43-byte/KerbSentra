from __future__ import annotations

import uuid

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "0010_phase10_workbench"
down_revision = "0009_phase9_incidents_response"
branch_labels = None
depends_on = None

_PERMISSION_IDS = (
    "80000000-0000-4000-8000-000000000001",
    "80000000-0000-4000-8000-000000000002",
)
_ADMIN_ROLE_IDS = (
    "20000000-0000-4000-8000-000000000001",
    "20000000-0000-4000-8000-000000000002",
)
_ANALYST_ROLE_ID = "20000000-0000-4000-8000-000000000003"
_VIEWER_ROLE_ID = "20000000-0000-4000-8000-000000000004"
_ALL_ROLE_IDS = _ADMIN_ROLE_IDS + (_ANALYST_ROLE_ID, _VIEWER_ROLE_ID)
_OPERATOR_ROLE_IDS = _ADMIN_ROLE_IDS + (_ANALYST_ROLE_ID,)
_JSONB = postgresql.JSONB(astext_type=sa.Text())


def _now(column: str = "created_at") -> sa.Column:
    return sa.Column(
        column,
        sa.DateTime(timezone=True),
        nullable=False,
        server_default=sa.text("now()"),
    )


def _grant_permission(permission_index: int, role_ids: tuple[str, ...]) -> None:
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
            "role_ids": [uuid.UUID(value) for value in role_ids],
            "permission_id": uuid.UUID(_PERMISSION_IDS[permission_index]),
        },
    )


def upgrade() -> None:
    op.create_table(
        "threat_indicators",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("indicator_type", sa.String(length=16), nullable=False),
        sa.Column("value", sa.String(length=255), nullable=False),
        sa.Column(
            "first_seen_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("data_class", sa.String(length=20), nullable=False),
        sa.CheckConstraint(
            "indicator_type IN ('ip', 'domain', 'sha256')",
            name="ck_threat_indicators_type",
        ),
        sa.CheckConstraint(
            "data_class IN ('lab_live', 'synthetic_fixture', 'demo')",
            name="ck_threat_indicators_data_class",
        ),
        sa.UniqueConstraint("indicator_type", "value", name="uq_threat_indicators_type_value"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_table(
        "threat_enrichments",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("indicator_id", sa.Uuid(), nullable=False),
        sa.Column("provider", sa.String(length=40), nullable=False),
        sa.Column("provider_ref", sa.String(length=255), nullable=True),
        sa.Column(
            "fetched_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("confidence", sa.Float(), nullable=True),
        sa.Column("attribution", sa.String(length=255), nullable=True),
        sa.Column("status", sa.String(length=24), nullable=False),
        sa.Column("raw", _JSONB, nullable=False),
        sa.CheckConstraint(
            "provider IN ('fixture', 'http')",
            name="ck_threat_enrichments_provider",
        ),
        sa.CheckConstraint(
            "status IN ('active', 'invalid_output', 'unavailable')",
            name="ck_threat_enrichments_status",
        ),
        sa.ForeignKeyConstraint(
            ["indicator_id"],
            ["threat_indicators.id"],
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "indicator_id",
            "provider",
            "provider_ref",
            "fetched_at",
            name="uq_threat_enrichments_indicator_provider_fetched",
        ),
    )
    op.create_index(
        "ix_threat_enrichments_indicator_fetched",
        "threat_enrichments",
        ["indicator_id", "fetched_at"],
        unique=False,
    )
    op.create_table(
        "detection_feedback_reviews",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("feedback_id", sa.Uuid(), nullable=False),
        sa.Column("rule_key", sa.String(length=80), nullable=False),
        sa.Column("rule_version", sa.String(length=32), nullable=True),
        sa.Column("status", sa.String(length=24), nullable=False),
        sa.Column("reason", sa.Text(), nullable=True),
        sa.Column("reviewed_by", sa.Uuid(), nullable=True),
        _now("created_at"),
        _now("updated_at"),
        sa.CheckConstraint(
            "status IN ('open', 'reviewed', 'rule_change_proposed', 'closed_no_change')",
            name="ck_detection_feedback_reviews_status",
        ),
        sa.ForeignKeyConstraint(["feedback_id"], ["alert_feedback.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["reviewed_by"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("feedback_id", name="uq_detection_feedback_reviews_feedback"),
    )
    op.create_index(
        "ix_detection_feedback_reviews_status_created",
        "detection_feedback_reviews",
        ["status", "created_at"],
        unique=False,
    )
    op.create_table(
        "investigation_quality_reviews",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("run_id", sa.Uuid(), nullable=False),
        sa.Column("method_version", sa.String(length=40), nullable=False),
        sa.Column("status", sa.String(length=24), nullable=False),
        sa.Column("result", _JSONB, nullable=False),
        sa.Column("recommendations", _JSONB, nullable=False),
        _now("created_at"),
        sa.CheckConstraint(
            "status IN ('passed', 'needs_review', 'invalid_output', 'unavailable')",
            name="ck_investigation_quality_reviews_status",
        ),
        sa.ForeignKeyConstraint(["run_id"], ["investigation_runs.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("run_id", "method_version", name="uq_investigation_quality_run_method"),
    )
    op.create_index(
        "ix_investigation_quality_reviews_run_created",
        "investigation_quality_reviews",
        ["run_id", "created_at"],
        unique=False,
    )

    permissions = [
        (uuid.UUID(_PERMISSION_IDS[0]), "intel.read", "Read threat intelligence records"),
        (uuid.UUID(_PERMISSION_IDS[1]), "intel.write", "Request threat intelligence enrichment"),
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
    _grant_permission(0, _ALL_ROLE_IDS)
    _grant_permission(1, _OPERATOR_ROLE_IDS)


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
    op.drop_index(
        "ix_investigation_quality_reviews_run_created",
        table_name="investigation_quality_reviews",
    )
    op.drop_table("investigation_quality_reviews")
    op.drop_index(
        "ix_detection_feedback_reviews_status_created",
        table_name="detection_feedback_reviews",
    )
    op.drop_table("detection_feedback_reviews")
    op.drop_index("ix_threat_enrichments_indicator_fetched", table_name="threat_enrichments")
    op.drop_table("threat_enrichments")
    op.drop_table("threat_indicators")
