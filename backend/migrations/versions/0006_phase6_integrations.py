from __future__ import annotations

import uuid

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "0006_phase6_integrations"
down_revision = "0005_alert_assignment"
branch_labels = None
depends_on = None

_PERMISSION_IDS = (
    "40000000-0000-4000-8000-000000000001",
    "40000000-0000-4000-8000-000000000002",
    "40000000-0000-4000-8000-000000000003",
    "40000000-0000-4000-8000-000000000004",
    "40000000-0000-4000-8000-000000000005",
    "40000000-0000-4000-8000-000000000006",
)
_SUPER_ADMIN_ROLE_ID = "20000000-0000-4000-8000-000000000001"
_ADMIN_ROLE_IDS = (
    "20000000-0000-4000-8000-000000000001",
    "20000000-0000-4000-8000-000000000002",
)
_READER_ROLE_IDS = (
    "20000000-0000-4000-8000-000000000003",
    "20000000-0000-4000-8000-000000000004",
)


def upgrade() -> None:
    op.create_table(
        "lab_authorizations",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("lab_name", sa.String(length=128), nullable=False),
        sa.Column("status", sa.String(length=20), nullable=False),
        sa.Column("scope", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("authorized_by", sa.String(length=256), nullable=False),
        sa.Column("approved_by_user_id", sa.Uuid(), nullable=True),
        sa.Column("starts_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("revoked_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("notes", sa.Text(), nullable=True),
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
            "status IN ('active', 'expired', 'revoked')", name="ck_lab_authorizations_status"
        ),
        sa.CheckConstraint("expires_at > starts_at", name="ck_lab_authorizations_window"),
        sa.ForeignKeyConstraint(["approved_by_user_id"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_lab_authorizations_status_expires",
        "lab_authorizations",
        ["status", "expires_at"],
        unique=False,
    )

    op.create_table(
        "integration_statuses",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("name", sa.String(length=64), nullable=False),
        sa.Column("kind", sa.String(length=20), nullable=False),
        sa.Column("mode", sa.String(length=20), nullable=False),
        sa.Column("status", sa.String(length=24), nullable=False),
        sa.Column("endpoint", sa.String(length=512), nullable=True),
        sa.Column("secret_ref", sa.String(length=128), nullable=True),
        sa.Column("api_version", sa.String(length=32), nullable=True),
        sa.Column("validation_status", sa.String(length=64), nullable=True),
        sa.Column("last_validated_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("last_sync_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("last_success_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("last_error_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("last_error_code", sa.String(length=100), nullable=True),
        sa.Column("last_error_detail", sa.Text(), nullable=True),
        sa.Column("counts", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("detail", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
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
        sa.CheckConstraint("kind IN ('wazuh', 'directory')", name="ck_integration_statuses_kind"),
        sa.CheckConstraint(
            "mode IN ('fixture', 'live', 'disabled', 'blocked')",
            name="ck_integration_statuses_mode",
        ),
        sa.CheckConstraint(
            "status IN ('connected', 'degraded', 'disconnected', 'blocked', "
            "'not_configured', 'fixture')",
            name="ck_integration_statuses_status",
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("name", name="uq_integration_statuses_name"),
    )

    op.create_table(
        "identities",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("source", sa.String(length=32), nullable=False),
        sa.Column("kind", sa.String(length=24), nullable=False),
        sa.Column("object_guid", sa.String(length=128), nullable=True),
        sa.Column("normalized_name", sa.String(length=256), nullable=False),
        sa.Column("sam_account_name", sa.String(length=128), nullable=True),
        sa.Column("user_principal_name", sa.String(length=320), nullable=True),
        sa.Column("sid", sa.String(length=128), nullable=True),
        sa.Column("display_name", sa.String(length=256), nullable=True),
        sa.Column("email", sa.String(length=320), nullable=True),
        sa.Column("enabled", sa.Boolean(), nullable=True),
        sa.Column("privilege_tier", sa.String(length=32), nullable=True),
        sa.Column("last_logon_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("password_last_set_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("when_created", sa.DateTime(timezone=True), nullable=True),
        sa.Column("data_class", sa.String(length=24), nullable=False),
        sa.Column("directory_synced", sa.Boolean(), nullable=False),
        sa.Column("lab_authorization_id", sa.Uuid(), nullable=True),
        sa.Column("last_seen_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("observation_count", sa.Integer(), nullable=False),
        sa.Column("attributes", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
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
            "source IN ('active_directory', 'windows_event', 'sysmon', 'wazuh', "
            "'event_observation')",
            name="ck_identities_source",
        ),
        sa.CheckConstraint(
            "kind IN ('user', 'privileged_user', 'service_account', 'computer', 'decoy')",
            name="ck_identities_kind",
        ),
        sa.CheckConstraint(
            "data_class IN ('lab_live', 'synthetic_fixture', 'demo')",
            name="ck_identities_data_class",
        ),
        sa.CheckConstraint(
            "kind != 'decoy' OR lab_authorization_id IS NOT NULL",
            name="ck_identities_decoy_authorization",
        ),
        sa.ForeignKeyConstraint(
            ["lab_authorization_id"], ["lab_authorizations.id"], ondelete="SET NULL"
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("source", "object_guid", name="uq_identities_source_guid"),
        sa.UniqueConstraint("source", "normalized_name", name="uq_identities_source_name"),
    )
    op.create_index(
        "ix_identities_source_last_seen", "identities", ["source", "last_seen_at"], unique=False
    )
    op.create_index(
        "ix_identities_kind_last_seen", "identities", ["kind", "last_seen_at"], unique=False
    )

    op.create_table(
        "assets",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("source", sa.String(length=32), nullable=False),
        sa.Column("asset_type", sa.String(length=24), nullable=False),
        sa.Column("object_guid", sa.String(length=128), nullable=True),
        sa.Column("normalized_name", sa.String(length=256), nullable=False),
        sa.Column("hostname", sa.String(length=256), nullable=True),
        sa.Column("fqdn", sa.String(length=320), nullable=True),
        sa.Column("ip_addresses", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("operating_system", sa.String(length=256), nullable=True),
        sa.Column("domain", sa.String(length=256), nullable=True),
        sa.Column("criticality", sa.String(length=20), nullable=False),
        sa.Column("data_class", sa.String(length=24), nullable=False),
        sa.Column("directory_synced", sa.Boolean(), nullable=False),
        sa.Column("last_seen_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("observation_count", sa.Integer(), nullable=False),
        sa.Column("attributes", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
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
            "source IN ('active_directory', 'windows_event', 'sysmon', 'wazuh', "
            "'event_observation')",
            name="ck_assets_source",
        ),
        sa.CheckConstraint(
            "asset_type IN ('workstation', 'server', 'domain_controller', 'unknown')",
            name="ck_assets_type",
        ),
        sa.CheckConstraint(
            "criticality IN ('unknown', 'low', 'medium', 'high', 'critical')",
            name="ck_assets_criticality",
        ),
        sa.CheckConstraint(
            "data_class IN ('lab_live', 'synthetic_fixture', 'demo')",
            name="ck_assets_data_class",
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("source", "object_guid", name="uq_assets_source_guid"),
        sa.UniqueConstraint("source", "normalized_name", name="uq_assets_source_name"),
    )
    op.create_index(
        "ix_assets_source_last_seen", "assets", ["source", "last_seen_at"], unique=False
    )
    op.create_index(
        "ix_assets_type_last_seen", "assets", ["asset_type", "last_seen_at"], unique=False
    )

    for table_name in ("normalized_events", "alerts"):
        op.add_column(
            table_name,
            sa.Column(
                "identity_id",
                sa.Uuid(),
                sa.ForeignKey("identities.id", ondelete="SET NULL"),
                nullable=True,
            ),
        )
        op.add_column(
            table_name,
            sa.Column(
                "target_identity_id",
                sa.Uuid(),
                sa.ForeignKey("identities.id", ondelete="SET NULL"),
                nullable=True,
            ),
        )
        op.add_column(
            table_name,
            sa.Column(
                "asset_id",
                sa.Uuid(),
                sa.ForeignKey("assets.id", ondelete="SET NULL"),
                nullable=True,
            ),
        )

    permissions = [
        (
            uuid.UUID(_PERMISSION_IDS[0]),
            "integrations.read",
            "Read integration status and inventory",
        ),
        (uuid.UUID(_PERMISSION_IDS[1]), "integrations.write", "Change integration configuration"),
        (
            uuid.UUID(_PERMISSION_IDS[2]),
            "integrations.sync",
            "Run bounded integration synchronization",
        ),
        (uuid.UUID(_PERMISSION_IDS[3]), "identities.read", "Read monitored identities"),
        (uuid.UUID(_PERMISSION_IDS[4]), "assets.read", "Read monitored assets"),
        (uuid.UUID(_PERMISSION_IDS[5]), "lab.authorize", "Create or revoke lab authorizations"),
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
            WHERE r.id IN :role_ids AND p.id IN :permission_ids
            ON CONFLICT DO NOTHING
            """
        ).bindparams(
            sa.bindparam("role_ids", expanding=True),
            sa.bindparam("permission_ids", expanding=True),
        ),
        {
            "role_ids": [uuid.UUID(value) for value in _ADMIN_ROLE_IDS],
            "permission_ids": [uuid.UUID(value) for value in _PERMISSION_IDS[:5]],
        },
    )
    op.get_bind().execute(
        sa.text(
            """
            INSERT INTO role_permissions (role_id, permission_id)
            SELECT r.id, p.id
            FROM roles r
            CROSS JOIN permissions p
            WHERE r.id = :role_id AND p.id = :permission_id
            ON CONFLICT DO NOTHING
            """
        ),
        {
            "role_id": uuid.UUID(_SUPER_ADMIN_ROLE_ID),
            "permission_id": uuid.UUID(_PERMISSION_IDS[5]),
        },
    )
    op.get_bind().execute(
        sa.text(
            """
            INSERT INTO role_permissions (role_id, permission_id)
            SELECT r.id, p.id
            FROM roles r
            CROSS JOIN permissions p
            WHERE r.id IN :role_ids AND p.name IN (
                'integrations.read', 'identities.read', 'assets.read'
            )
            ON CONFLICT DO NOTHING
            """
        ).bindparams(sa.bindparam("role_ids", expanding=True)),
        {"role_ids": [uuid.UUID(value) for value in _READER_ROLE_IDS]},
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
    for table_name in ("alerts", "normalized_events"):
        op.drop_column(table_name, "asset_id")
        op.drop_column(table_name, "target_identity_id")
        op.drop_column(table_name, "identity_id")
    op.drop_index("ix_assets_type_last_seen", table_name="assets")
    op.drop_index("ix_assets_source_last_seen", table_name="assets")
    op.drop_table("assets")
    op.drop_index("ix_identities_kind_last_seen", table_name="identities")
    op.drop_index("ix_identities_source_last_seen", table_name="identities")
    op.drop_table("identities")
    op.drop_table("integration_statuses")
    op.drop_index("ix_lab_authorizations_status_expires", table_name="lab_authorizations")
    op.drop_table("lab_authorizations")
