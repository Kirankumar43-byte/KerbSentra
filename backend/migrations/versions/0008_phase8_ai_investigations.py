from __future__ import annotations

import uuid

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "0008_phase8_ai_investigations"
down_revision = "0007_phase7_identity_intel"
branch_labels = None
depends_on = None

_PERMISSION_IDS = (
    "60000000-0000-4000-8000-000000000001",
    "60000000-0000-4000-8000-000000000002",
    "60000000-0000-4000-8000-000000000003",
)
_ADMIN_ROLE_IDS = (
    "20000000-0000-4000-8000-000000000001",
    "20000000-0000-4000-8000-000000000002",
)
_ANALYST_ROLE_ID = "20000000-0000-4000-8000-000000000003"
_VIEWER_ROLE_ID = "20000000-0000-4000-8000-000000000004"
_OPERATOR_ROLE_IDS = _ADMIN_ROLE_IDS + (_ANALYST_ROLE_ID,)
_ALL_ROLE_IDS = _ADMIN_ROLE_IDS + (_ANALYST_ROLE_ID, _VIEWER_ROLE_ID)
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
        "model_configurations",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("provider", sa.String(length=24), nullable=False),
        sa.Column("model_name", sa.String(length=128), nullable=False),
        sa.Column("base_url", sa.String(length=512), nullable=False),
        sa.Column("enabled", sa.Boolean(), nullable=False),
        sa.Column("secret_ref", sa.String(length=255), nullable=True),
        _now(),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.CheckConstraint("provider IN ('ollama')", name="ck_model_configurations_provider"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "uq_model_configurations_enabled",
        "model_configurations",
        ["enabled"],
        unique=True,
        postgresql_where=sa.text("enabled"),
    )

    op.create_table(
        "investigation_runs",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("subject_type", sa.String(length=16), nullable=False),
        sa.Column("subject_id", sa.Uuid(), nullable=False),
        sa.Column("model_configuration_id", sa.Uuid(), nullable=True),
        sa.Column("status", sa.String(length=20), nullable=False),
        sa.Column("request_sha256", sa.String(length=64), nullable=False),
        sa.Column("provider", sa.String(length=24), nullable=False),
        sa.Column("model_name", sa.String(length=128), nullable=False),
        sa.Column("context_schema_version", sa.String(length=40), nullable=False),
        sa.Column("output_schema_version", sa.String(length=40), nullable=False),
        sa.Column("response", _JSONB, nullable=True),
        sa.Column("error", sa.Text(), nullable=True),
        sa.Column("created_by", sa.Uuid(), nullable=True),
        _now(),
        sa.Column("finished_at", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint(
            "subject_type IN ('identity', 'asset')", name="ck_investigation_runs_subject_type"
        ),
        sa.CheckConstraint(
            "status IN ('completed', 'invalid_output', 'unavailable')",
            name="ck_investigation_runs_status",
        ),
        sa.ForeignKeyConstraint(
            ["model_configuration_id"],
            ["model_configurations.id"],
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(["created_by"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_investigation_runs_subject_created",
        "investigation_runs",
        ["subject_type", "subject_id", "created_at"],
        unique=False,
    )
    op.create_index(
        "ix_investigation_runs_created_by_created",
        "investigation_runs",
        ["created_by", "created_at"],
        unique=False,
    )

    permissions = [
        (
            uuid.UUID(_PERMISSION_IDS[0]),
            "ai.invoke",
            "Run an optional AI investigation over stored records",
        ),
        (
            uuid.UUID(_PERMISSION_IDS[1]),
            "ai.read",
            "Read validated AI investigation runs",
        ),
        (
            uuid.UUID(_PERMISSION_IDS[2]),
            "ai.configure",
            "Configure the optional AI model provider",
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
    _grant_permission(0, _OPERATOR_ROLE_IDS)
    _grant_permission(1, _ALL_ROLE_IDS)
    _grant_permission(2, _ADMIN_ROLE_IDS)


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
    op.drop_index("ix_investigation_runs_created_by_created", table_name="investigation_runs")
    op.drop_index("ix_investigation_runs_subject_created", table_name="investigation_runs")
    op.drop_table("investigation_runs")
    op.drop_index("uq_model_configurations_enabled", table_name="model_configurations")
    op.drop_table("model_configurations")
