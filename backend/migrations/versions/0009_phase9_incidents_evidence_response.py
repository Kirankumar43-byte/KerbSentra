from __future__ import annotations

import uuid

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "0009_phase9_incidents_response"
down_revision = "0008_phase8_ai_investigations"
branch_labels = None
depends_on = None

_PERMISSION_IDS = (
    "70000000-0000-4000-8000-000000000001",
    "70000000-0000-4000-8000-000000000002",
    "70000000-0000-4000-8000-000000000003",
    "70000000-0000-4000-8000-000000000004",
    "70000000-0000-4000-8000-000000000005",
    "70000000-0000-4000-8000-000000000006",
    "70000000-0000-4000-8000-000000000007",
    "70000000-0000-4000-8000-000000000008",
)
_PLAYBOOK_IDS = (
    "71000000-0000-4000-8000-000000000001",
    "71000000-0000-4000-8000-000000000002",
    "71000000-0000-4000-8000-000000000003",
    "71000000-0000-4000-8000-000000000004",
    "71000000-0000-4000-8000-000000000005",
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
        "incidents",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("title", sa.String(length=200), nullable=False),
        sa.Column("severity", sa.String(length=16), nullable=False),
        sa.Column("status", sa.String(length=24), nullable=False),
        sa.Column("assigned_to", sa.Uuid(), nullable=True),
        sa.Column("opened_by", sa.Uuid(), nullable=True),
        sa.Column("closed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("closure_summary", sa.Text(), nullable=True),
        _now(),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.CheckConstraint(
            "severity IN ('low', 'medium', 'high', 'critical')", name="ck_incidents_severity"
        ),
        sa.CheckConstraint(
            "status IN ('new', 'investigating', 'contained_simulated', 'closed')",
            name="ck_incidents_status",
        ),
        sa.ForeignKeyConstraint(["assigned_to"], ["users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["opened_by"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_incidents_status_created", "incidents", ["status", "created_at"])
    op.create_index("ix_incidents_severity_created", "incidents", ["severity", "created_at"])
    op.create_index("ix_incidents_assigned_created", "incidents", ["assigned_to", "created_at"])

    op.add_column("investigation_runs", sa.Column("incident_id", sa.Uuid(), nullable=True))
    op.create_foreign_key(
        "fk_investigation_runs_incident",
        "investigation_runs",
        "incidents",
        ["incident_id"],
        ["id"],
        ondelete="CASCADE",
    )
    op.create_index(
        "ix_investigation_runs_incident_created",
        "investigation_runs",
        ["incident_id", "created_at"],
    )

    op.create_table(
        "incident_events",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("incident_id", sa.Uuid(), nullable=False),
        sa.Column("normalized_event_id", sa.Uuid(), nullable=True),
        sa.Column("alert_id", sa.Uuid(), nullable=True),
        sa.Column("relation", sa.String(length=16), nullable=False),
        sa.Column("added_by", sa.Uuid(), nullable=True),
        _now(),
        sa.CheckConstraint(
            "relation IN ('trigger', 'context', 'analyst_added')",
            name="ck_incident_events_relation",
        ),
        sa.CheckConstraint(
            "(normalized_event_id IS NOT NULL AND alert_id IS NULL) OR "
            "(normalized_event_id IS NULL AND alert_id IS NOT NULL)",
            name="ck_incident_events_source",
        ),
        sa.ForeignKeyConstraint(["incident_id"], ["incidents.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(
            ["normalized_event_id"], ["normalized_events.id"], ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(["alert_id"], ["alerts.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["added_by"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "incident_id",
            "normalized_event_id",
            "relation",
            name="uq_incident_events_incident_event_relation",
        ),
        sa.UniqueConstraint(
            "incident_id",
            "alert_id",
            "relation",
            name="uq_incident_events_incident_alert_relation",
        ),
    )
    op.create_index(
        "ix_incident_events_incident_created", "incident_events", ["incident_id", "created_at"]
    )

    op.create_table(
        "incident_notes",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("incident_id", sa.Uuid(), nullable=False),
        sa.Column("author_user_id", sa.Uuid(), nullable=True),
        sa.Column("body", sa.Text(), nullable=False),
        _now(),
        sa.ForeignKeyConstraint(["incident_id"], ["incidents.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["author_user_id"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_incident_notes_incident_created", "incident_notes", ["incident_id", "created_at"]
    )

    op.create_table(
        "evidence",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("incident_id", sa.Uuid(), nullable=False),
        sa.Column("normalized_event_id", sa.Uuid(), nullable=True),
        sa.Column("sha256", sa.String(length=64), nullable=False),
        sa.Column("source_type", sa.String(length=16), nullable=False),
        sa.Column("source_identifier", sa.String(length=512), nullable=False),
        _now("collected_at"),
        sa.Column("collected_by", sa.Uuid(), nullable=True),
        sa.Column("storage_ref", sa.String(length=512), nullable=False),
        sa.Column("data_class", sa.String(length=24), nullable=False),
        sa.Column("mime_type", sa.String(length=128), nullable=True),
        sa.Column("byte_size", sa.Integer(), nullable=False),
        sa.Column("original_filename", sa.String(length=255), nullable=True),
        sa.CheckConstraint(
            "source_type IN ('event', 'upload', 'export')", name="ck_evidence_source_type"
        ),
        sa.CheckConstraint("char_length(sha256) = 64", name="ck_evidence_sha256_length"),
        sa.ForeignKeyConstraint(["incident_id"], ["incidents.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(
            ["normalized_event_id"], ["normalized_events.id"], ondelete="SET NULL"
        ),
        sa.ForeignKeyConstraint(["collected_by"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "incident_id", "normalized_event_id", name="uq_evidence_incident_event"
        ),
    )
    op.create_index("ix_evidence_incident_collected", "evidence", ["incident_id", "collected_at"])

    op.create_table(
        "evidence_custody",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("evidence_id", sa.Uuid(), nullable=False),
        sa.Column("action", sa.String(length=16), nullable=False),
        sa.Column("actor_user_id", sa.Uuid(), nullable=True),
        _now("at"),
        sa.Column("detail", _JSONB, nullable=False),
        sa.Column("sha256", sa.String(length=64), nullable=True),
        sa.Column("matched", sa.Boolean(), nullable=True),
        sa.CheckConstraint(
            "action IN ('collected', 'transferred', 'verified', 'exported')",
            name="ck_evidence_custody_action",
        ),
        sa.ForeignKeyConstraint(["evidence_id"], ["evidence.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["actor_user_id"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_evidence_custody_evidence_at", "evidence_custody", ["evidence_id", "at"])

    op.create_table(
        "playbooks",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("key", sa.String(length=128), nullable=False),
        sa.Column("title", sa.String(length=200), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("mode", sa.String(length=16), nullable=False),
        sa.Column("action_type", sa.String(length=32), nullable=False),
        sa.Column("enabled", sa.Boolean(), nullable=False),
        _now(),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.CheckConstraint("mode IN ('simulation', 'live')", name="ck_playbooks_mode"),
        sa.CheckConstraint(
            "action_type IN ('disable_account', 'lock_account', 'block_ip', 'revoke_sessions')",
            name="ck_playbooks_action_type",
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("key", name="uq_playbooks_key"),
    )

    op.create_table(
        "response_approvals",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("playbook_id", sa.Uuid(), nullable=False),
        sa.Column("incident_id", sa.Uuid(), nullable=False),
        sa.Column("requested_by", sa.Uuid(), nullable=True),
        sa.Column("approved_by", sa.Uuid(), nullable=True),
        sa.Column("target_type", sa.String(length=16), nullable=False),
        sa.Column("target_identifier", sa.String(length=255), nullable=False),
        sa.Column("environment_name", sa.String(length=128), nullable=False),
        sa.Column("status", sa.String(length=16), nullable=False),
        sa.Column("reason", sa.Text(), nullable=False),
        sa.Column("decided_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("consumed_at", sa.DateTime(timezone=True), nullable=True),
        _now(),
        sa.CheckConstraint(
            "target_type IN ('identity', 'asset', 'ip_address', 'session')",
            name="ck_response_approvals_target_type",
        ),
        sa.CheckConstraint(
            "status IN ('pending', 'approved', 'rejected', 'expired', 'consumed')",
            name="ck_response_approvals_status",
        ),
        sa.CheckConstraint(
            "approved_by IS NULL OR requested_by IS NULL OR approved_by <> requested_by",
            name="ck_response_approvals_second_person",
        ),
        sa.ForeignKeyConstraint(["playbook_id"], ["playbooks.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["incident_id"], ["incidents.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["requested_by"], ["users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["approved_by"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_response_approvals_incident_created",
        "response_approvals",
        ["incident_id", "created_at"],
    )
    op.create_index(
        "ix_response_approvals_status_expires", "response_approvals", ["status", "expires_at"]
    )

    op.create_table(
        "response_executions",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("approval_id", sa.Uuid(), nullable=False),
        sa.Column("incident_id", sa.Uuid(), nullable=False),
        sa.Column("playbook_id", sa.Uuid(), nullable=False),
        sa.Column("mode", sa.String(length=16), nullable=False),
        sa.Column("status", sa.String(length=16), nullable=False),
        _now("started_at"),
        sa.Column("finished_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("result", _JSONB, nullable=False),
        sa.Column("rollback_detail", _JSONB, nullable=True),
        sa.Column("actor_user_id", sa.Uuid(), nullable=True),
        sa.Column("lab_authorization_id", sa.Uuid(), nullable=True),
        _now(),
        sa.CheckConstraint("mode IN ('simulation', 'live')", name="ck_response_executions_mode"),
        sa.CheckConstraint(
            "status IN ('queued', 'succeeded', 'failed', 'rolled_back')",
            name="ck_response_executions_status",
        ),
        sa.CheckConstraint(
            "mode = 'simulation' OR lab_authorization_id IS NOT NULL",
            name="ck_response_executions_lab_authorization",
        ),
        sa.ForeignKeyConstraint(["approval_id"], ["response_approvals.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["incident_id"], ["incidents.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["playbook_id"], ["playbooks.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["actor_user_id"], ["users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(
            ["lab_authorization_id"], ["lab_authorizations.id"], ondelete="SET NULL"
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("approval_id", name="uq_response_executions_approval"),
    )
    op.create_index(
        "ix_response_executions_incident_created",
        "response_executions",
        ["incident_id", "created_at"],
    )

    playbooks = [
        (
            uuid.UUID(_PLAYBOOK_IDS[0]),
            "disable-account-simulation",
            "Disable account (simulation)",
            "Record a simulated account disable. No directory change is performed.",
            "simulation",
            "disable_account",
            True,
        ),
        (
            uuid.UUID(_PLAYBOOK_IDS[1]),
            "lock-account-simulation",
            "Lock account (simulation)",
            "Record a simulated account lock. No directory change is performed.",
            "simulation",
            "lock_account",
            True,
        ),
        (
            uuid.UUID(_PLAYBOOK_IDS[2]),
            "block-ip-simulation",
            "Block IP (simulation)",
            "Record a simulated IP block. No network control is changed.",
            "simulation",
            "block_ip",
            True,
        ),
        (
            uuid.UUID(_PLAYBOOK_IDS[3]),
            "revoke-sessions-simulation",
            "Revoke sessions (simulation)",
            "Record a simulated session revocation. No session is terminated.",
            "simulation",
            "revoke_sessions",
            True,
        ),
        (
            uuid.UUID(_PLAYBOOK_IDS[4]),
            "disable-account-live",
            "Disable account (live, disabled)",
            "Reserved future live playbook. It is disabled and unreachable in Phase 9.",
            "live",
            "disable_account",
            False,
        ),
    ]
    op.bulk_insert(
        sa.table(
            "playbooks",
            sa.column("id", sa.Uuid()),
            sa.column("key", sa.String()),
            sa.column("title", sa.String()),
            sa.column("description", sa.String()),
            sa.column("mode", sa.String()),
            sa.column("action_type", sa.String()),
            sa.column("enabled", sa.Boolean()),
        ),
        [
            {
                "id": identifier,
                "key": key,
                "title": title,
                "description": description,
                "mode": mode,
                "action_type": action_type,
                "enabled": enabled,
            }
            for identifier, key, title, description, mode, action_type, enabled in playbooks
        ],
    )

    permissions = [
        (uuid.UUID(_PERMISSION_IDS[0]), "incidents.read", "Read incident cases"),
        (uuid.UUID(_PERMISSION_IDS[1]), "incidents.write", "Create and update incident cases"),
        (uuid.UUID(_PERMISSION_IDS[2]), "evidence.read", "Read evidence metadata and custody"),
        (uuid.UUID(_PERMISSION_IDS[3]), "evidence.write", "Collect and verify evidence"),
        (uuid.UUID(_PERMISSION_IDS[4]), "response.read", "Read playbooks and response records"),
        (uuid.UUID(_PERMISSION_IDS[5]), "response.request", "Request a response approval"),
        (uuid.UUID(_PERMISSION_IDS[6]), "response.approve", "Approve or reject a response request"),
        (uuid.UUID(_PERMISSION_IDS[7]), "response.execute", "Execute an approved simulation"),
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
    _grant_permission(2, _ALL_ROLE_IDS)
    _grant_permission(3, _OPERATOR_ROLE_IDS)
    _grant_permission(4, _ALL_ROLE_IDS)
    _grant_permission(5, _OPERATOR_ROLE_IDS)
    _grant_permission(6, _ADMIN_ROLE_IDS)
    _grant_permission(7, _ADMIN_ROLE_IDS)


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
    op.get_bind().execute(
        sa.text("DELETE FROM playbooks WHERE id IN :playbook_ids").bindparams(
            sa.bindparam("playbook_ids", expanding=True)
        ),
        {"playbook_ids": [uuid.UUID(value) for value in _PLAYBOOK_IDS]},
    )
    op.drop_index("ix_response_executions_incident_created", table_name="response_executions")
    op.drop_table("response_executions")
    op.drop_index("ix_response_approvals_status_expires", table_name="response_approvals")
    op.drop_index("ix_response_approvals_incident_created", table_name="response_approvals")
    op.drop_table("response_approvals")
    op.drop_table("playbooks")
    op.drop_index("ix_evidence_custody_evidence_at", table_name="evidence_custody")
    op.drop_table("evidence_custody")
    op.drop_index("ix_evidence_incident_collected", table_name="evidence")
    op.drop_table("evidence")
    op.drop_index("ix_incident_notes_incident_created", table_name="incident_notes")
    op.drop_table("incident_notes")
    op.drop_index("ix_incident_events_incident_created", table_name="incident_events")
    op.drop_table("incident_events")
    op.drop_index("ix_investigation_runs_incident_created", table_name="investigation_runs")
    op.drop_constraint("fk_investigation_runs_incident", "investigation_runs", type_="foreignkey")
    op.drop_column("investigation_runs", "incident_id")
    op.drop_index("ix_incidents_assigned_created", table_name="incidents")
    op.drop_index("ix_incidents_severity_created", table_name="incidents")
    op.drop_index("ix_incidents_status_created", table_name="incidents")
    op.drop_table("incidents")
