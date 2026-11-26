from __future__ import annotations

import uuid
from datetime import UTC, datetime
from typing import Any

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "0004_phase5_detections"
down_revision = "0003_constraint_alignment"
branch_labels = None
depends_on = None

_PERMISSION_IDS = (
    "30000000-0000-4000-8000-000000000001",
    "30000000-0000-4000-8000-000000000002",
    "30000000-0000-4000-8000-000000000003",
    "30000000-0000-4000-8000-000000000004",
    "30000000-0000-4000-8000-000000000005",
)

_ADMIN_ROLE_IDS = (
    "20000000-0000-4000-8000-000000000001",
    "20000000-0000-4000-8000-000000000002",
)
_ANALYST_ROLE_IDS = ("20000000-0000-4000-8000-000000000003",)
_VIEWER_ROLE_IDS = ("20000000-0000-4000-8000-000000000004",)


def _condition(fields: list[dict[str, Any]]) -> dict[str, Any]:
    return {"all": fields}


def _eq(field: str, value: Any) -> dict[str, Any]:
    return {"field": field, "op": "eq", "value": value}


def _in(field: str, values: list[Any]) -> dict[str, Any]:
    return {"field": field, "op": "in", "values": values}


def _present(field: str) -> dict[str, Any]:
    return {"field": field, "op": "present"}


def _contains(field: str, value: str) -> dict[str, Any]:
    return {"field": field, "op": "contains", "value": value}


def _definition(
    *,
    providers: list[str],
    selection: dict[str, Any],
    required_fields: list[str],
    correlation_fields: list[str],
    window_seconds: int,
    count: int,
    distinct_field: str | None = None,
    distinct_min: int | None = None,
    dedupe_bucket_seconds: int | None = None,
    suppression_seconds: int = 900,
) -> dict[str, Any]:
    return {
        "schema_version": 1,
        "required_sources": providers,
        "required_fields": required_fields,
        "selection": selection,
        "correlation": {"fields": correlation_fields},
        "window_seconds": window_seconds,
        "threshold": {
            "count": count,
            "distinct_field": distinct_field,
            "distinct_min": distinct_min,
        },
        "dedupe_bucket_seconds": dedupe_bucket_seconds or window_seconds,
        "suppression_seconds": suppression_seconds,
        "evidence_fields": [
            "id",
            "occurred_at",
            "provider",
            "event_code",
            "action",
            "outcome",
            "identity_name",
            "target_identity_name",
            "asset_name",
            "source_ip",
            "attributes",
        ],
    }


def _attack(identifier: str, name: str) -> dict[str, str]:
    return {"id": identifier, "name": name}


_RULES: list[dict[str, Any]] = [
    {
        "key": "KS-WIN-001",
        "title": "Repeated authentication failures",
        "description": "Detects repeated failed logons for one account inside a bounded window.",
        "severity": "high",
        "rationale": "Repeated failures can indicate password guessing against a known account.",
        "false_positive_notes": (
            "Service accounts, stale credentials, and user lockouts may trigger this rule."
        ),
        "mitre": [_attack("T1110", "Brute Force")],
        "definition": _definition(
            providers=["security"],
            selection=_condition(
                [
                    _eq("action", "logon_failed"),
                    _eq("outcome", "failure"),
                    _present("identity_name"),
                ]
            ),
            required_fields=["action", "outcome", "identity_name"],
            correlation_fields=["identity_name"],
            window_seconds=300,
            count=5,
        ),
    },
    {
        "key": "KS-WIN-002",
        "title": "Password spray pattern",
        "description": "Detects one source failing authentication against several accounts.",
        "severity": "high",
        "rationale": "Many account failures from one source are consistent with password spraying.",
        "false_positive_notes": (
            "Security scanners and shared proxy infrastructure may trigger this rule."
        ),
        "mitre": [_attack("T1110.003", "Password Spraying")],
        "definition": _definition(
            providers=["security"],
            selection=_condition(
                [
                    _eq("action", "logon_failed"),
                    _eq("outcome", "failure"),
                    _present("source_ip"),
                    _present("identity_name"),
                ]
            ),
            required_fields=["action", "outcome", "source_ip", "identity_name"],
            correlation_fields=["source_ip"],
            window_seconds=600,
            count=5,
            distinct_field="identity_name",
            distinct_min=5,
        ),
    },
    {
        "key": "KS-WIN-003",
        "title": "Account lockout cluster",
        "description": "Detects repeated account lockout events for one account.",
        "severity": "medium",
        "rationale": "Lockout clusters can follow noisy guessing or targeted denial of service.",
        "false_positive_notes": (
            "Help desk resets and domain policy tests may create lockout clusters."
        ),
        "mitre": [_attack("T1110", "Brute Force")],
        "definition": _definition(
            providers=["security"],
            selection=_condition([_eq("action", "account_locked"), _present("identity_name")]),
            required_fields=["action", "identity_name"],
            correlation_fields=["identity_name"],
            window_seconds=900,
            count=2,
        ),
    },
    {
        "key": "KS-WIN-004",
        "title": "Suspicious account creation cluster",
        "description": "Detects multiple local account creations on one asset.",
        "severity": "high",
        "rationale": "Clustered account creation can indicate persistent access preparation.",
        "false_positive_notes": (
            "Provisioning batches and build processes may create several accounts."
        ),
        "mitre": [_attack("T1136.001", "Local Account")],
        "definition": _definition(
            providers=["security"],
            selection=_condition([_eq("action", "user_account_created"), _present("asset_name")]),
            required_fields=["action", "asset_name"],
            correlation_fields=["asset_name"],
            window_seconds=600,
            count=2,
        ),
    },
    {
        "key": "KS-WIN-005",
        "title": "Privileged group membership change",
        "description": "Detects repeated privileged group membership changes by one actor.",
        "severity": "high",
        "rationale": "Repeated privileged group changes can indicate account manipulation.",
        "false_positive_notes": (
            "Approved administrative provisioning often performs group changes."
        ),
        "mitre": [_attack("T1098", "Account Manipulation")],
        "definition": _definition(
            providers=["security"],
            selection=_condition(
                [
                    _in("action", ["member_added_to_group", "member_added_to_universal_group"]),
                    _present("target_identity_name"),
                ]
            ),
            required_fields=["action", "target_identity_name"],
            correlation_fields=["target_identity_name"],
            window_seconds=900,
            count=2,
        ),
    },
    {
        "key": "KS-WIN-006",
        "title": "Privilege escalation indicators",
        "description": (
            "Detects special privilege assignment or explicit credential logon clusters."
        ),
        "severity": "high",
        "rationale": "Special privileges and explicit credentials can precede lateral access.",
        "false_positive_notes": (
            "Administrative maintenance can legitimately assign special privileges."
        ),
        "mitre": [_attack("T1098", "Account Manipulation")],
        "definition": _definition(
            providers=["security"],
            selection=_condition(
                [
                    _in("action", ["special_privilege_assigned", "explicit_credential_logon"]),
                    _present("identity_name"),
                ]
            ),
            required_fields=["action", "identity_name"],
            correlation_fields=["identity_name"],
            window_seconds=600,
            count=2,
            distinct_field="action",
            distinct_min=2,
        ),
    },
    {
        "key": "KS-WIN-007",
        "title": "Kerberos anomaly cluster",
        "description": (
            "Detects mixed Kerberos ticket and preauthentication failures for one account."
        ),
        "severity": "medium",
        "rationale": "Mixed Kerberos failures can indicate ticket abuse or guessing.",
        "false_positive_notes": "Clock skew and service restarts can generate Kerberos failures.",
        "mitre": [_attack("T1558", "Steal or Forge Kerberos Tickets")],
        "definition": _definition(
            providers=["security"],
            selection=_condition(
                [
                    _in(
                        "action",
                        [
                            "kerberos_ticket_requested",
                            "kerberos_service_ticket_requested",
                            "kerberos_preauthentication_failed",
                        ],
                    ),
                    _present("identity_name"),
                ]
            ),
            required_fields=["action", "identity_name"],
            correlation_fields=["identity_name"],
            window_seconds=900,
            count=3,
            distinct_field="action",
            distinct_min=2,
        ),
    },
    {
        "key": "KS-WIN-008",
        "title": "Suspicious PowerShell execution",
        "description": "Detects process creation events with PowerShell command lines.",
        "severity": "high",
        "rationale": (
            "PowerShell command lines can indicate scripted execution "
            "or living-off-the-land activity."
        ),
        "false_positive_notes": "Administration automation frequently uses PowerShell.",
        "mitre": [_attack("T1059.001", "PowerShell")],
        "definition": _definition(
            providers=["sysmon"],
            selection=_condition(
                [
                    _eq("action", "process_created"),
                    _contains("attributes.command_line", "powershell"),
                ]
            ),
            required_fields=["action", "attributes.command_line", "asset_name"],
            correlation_fields=["asset_name"],
            window_seconds=600,
            count=1,
        ),
    },
    {
        "key": "KS-WIN-009",
        "title": "Lateral movement indicators",
        "description": (
            "Detects one source reaching several assets through logon or network activity."
        ),
        "severity": "critical",
        "rationale": "Multiple assets from one source can indicate lateral movement.",
        "false_positive_notes": "Management servers and scanners commonly contact many assets.",
        "mitre": [_attack("T1021", "Remote Services")],
        "definition": _definition(
            providers=["security", "sysmon"],
            selection=_condition(
                [
                    _in("action", ["logon", "explicit_credential_logon", "network_connection"]),
                    _present("source_ip"),
                    _present("asset_name"),
                ]
            ),
            required_fields=["action", "source_ip", "asset_name"],
            correlation_fields=["source_ip"],
            window_seconds=900,
            count=3,
            distinct_field="asset_name",
            distinct_min=3,
        ),
    },
    {
        "key": "KS-WIN-010",
        "title": "Suspicious logon pattern",
        "description": "Detects successful logons for one account from several source addresses.",
        "severity": "medium",
        "rationale": "Several source addresses for one account can indicate credential misuse.",
        "false_positive_notes": (
            "VPNs, roaming users, and shared services may use several addresses."
        ),
        "mitre": [_attack("T1078", "Valid Accounts")],
        "definition": _definition(
            providers=["security"],
            selection=_condition(
                [
                    _eq("action", "logon"),
                    _eq("outcome", "success"),
                    _present("source_ip"),
                    _present("identity_name"),
                ]
            ),
            required_fields=["action", "outcome", "source_ip", "identity_name"],
            correlation_fields=["identity_name"],
            window_seconds=3600,
            count=3,
            distinct_field="source_ip",
            distinct_min=3,
        ),
    },
    {
        "key": "KS-WIN-011",
        "title": "Disabled account authentication attempt",
        "description": "Detects authentication failures with a disabled-account status code.",
        "severity": "medium",
        "rationale": (
            "Authentication attempts against disabled accounts may indicate stale "
            "or abused credentials."
        ),
        "false_positive_notes": "Scheduled tasks and stale services may attempt disabled accounts.",
        "mitre": [_attack("T1078", "Valid Accounts")],
        "definition": _definition(
            providers=["security"],
            selection=_condition(
                [
                    _in("action", ["logon_failed", "ntlm_authentication"]),
                    _contains("attributes.Status", "0xc0000072"),
                    _present("identity_name"),
                ]
            ),
            required_fields=["action", "attributes.Status", "identity_name"],
            correlation_fields=["identity_name"],
            window_seconds=600,
            count=1,
        ),
    },
    {
        "key": "KS-WIN-012",
        "title": "Security configuration change cluster",
        "description": (
            "Detects several security-relevant configuration or account changes on one asset."
        ),
        "severity": "medium",
        "rationale": "Clustered configuration changes can indicate defense impairment.",
        "false_positive_notes": "Approved hardening and deployment activity may create clusters.",
        "mitre": [_attack("T1562", "Impair Defenses")],
        "definition": _definition(
            providers=["security", "sysmon"],
            selection=_condition(
                [
                    _in(
                        "action",
                        [
                            "registry_key_created",
                            "registry_value_set",
                            "user_account_disabled",
                            "local_group_created",
                        ],
                    ),
                    _present("asset_name"),
                ]
            ),
            required_fields=["action", "asset_name"],
            correlation_fields=["asset_name"],
            window_seconds=900,
            count=2,
        ),
    },
]


_EXTRA_TESTS = [
    ("KS-WIN-001", "boundary_window", "boundary", "KS-WIN-001.boundary", {"alert": False}),
    ("KS-WIN-001", "duplicate_evidence", "duplicate", "KS-WIN-001.duplicate", {"alert": True}),
    ("KS-WIN-002", "out_of_order", "out_of_order", "KS-WIN-002.out_of_order", {"alert": True}),
    (
        "KS-WIN-003",
        "missing_field",
        "missing_field",
        "KS-WIN-003.missing_field",
        {"not_evaluable": True},
    ),
    ("KS-WIN-004", "malformed_record", "malformed", "KS-WIN-004.malformed", {"ignored": True}),
    ("KS-WIN-007", "timezone_normalization", "timezone", "KS-WIN-007.timezone", {"alert": True}),
    ("KS-WIN-010", "clock_skew", "clock_skew", "KS-WIN-010.clock_skew", {"alert": True}),
]


def _permission_table() -> sa.Table:
    return sa.table(
        "permissions",
        sa.column("id", sa.Uuid()),
        sa.column("name", sa.String()),
        sa.column("description", sa.String()),
    )


def _role_permission_table() -> sa.Table:
    return sa.table(
        "role_permissions",
        sa.column("role_id", sa.Uuid()),
        sa.column("permission_id", sa.Uuid()),
    )


def _detection_rule_table() -> sa.Table:
    return sa.table(
        "detection_rules",
        sa.column("id", sa.Uuid()),
        sa.column("key", sa.String()),
        sa.column("title", sa.String()),
        sa.column("description", sa.Text()),
        sa.column("status", sa.String()),
    )


def _detection_version_table() -> sa.Table:
    return sa.table(
        "detection_versions",
        sa.column("id", sa.Uuid()),
        sa.column("rule_id", sa.Uuid()),
        sa.column("version", sa.String()),
        sa.column("severity", sa.String()),
        sa.column("rationale", sa.Text()),
        sa.column("false_positive_notes", sa.Text()),
        sa.column("source_type", sa.String()),
        sa.column("definition", postgresql.JSONB()),
        sa.column("sigma_source", sa.Text()),
        sa.column("sigma_sha256", sa.String()),
        sa.column("provenance", postgresql.JSONB()),
        sa.column("mitre_techniques", postgresql.JSONB()),
        sa.column("enabled", sa.Boolean()),
        sa.column("published_at", sa.DateTime(timezone=True)),
    )


def _detection_test_table() -> sa.Table:
    return sa.table(
        "detection_tests",
        sa.column("id", sa.Uuid()),
        sa.column("version_id", sa.Uuid()),
        sa.column("name", sa.String()),
        sa.column("kind", sa.String()),
        sa.column("fixture_name", sa.String()),
        sa.column("expected", postgresql.JSONB()),
    )


def upgrade() -> None:
    op.create_table(
        "detection_rules",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("key", sa.String(length=80), nullable=False),
        sa.Column("title", sa.String(length=200), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("status", sa.String(length=20), nullable=False),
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
            "status IN ('draft', 'active', 'disabled')",
            name="ck_detection_rules_status",
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("key", name="uq_detection_rules_key"),
    )
    op.create_index(
        "ix_detection_rules_status_key", "detection_rules", ["status", "key"], unique=False
    )

    op.create_table(
        "detection_versions",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("rule_id", sa.Uuid(), nullable=False),
        sa.Column("version", sa.String(length=20), nullable=False),
        sa.Column("severity", sa.String(length=20), nullable=False),
        sa.Column("rationale", sa.Text(), nullable=False),
        sa.Column("false_positive_notes", sa.Text(), nullable=False),
        sa.Column("source_type", sa.String(length=20), nullable=False),
        sa.Column("definition", postgresql.JSONB(), nullable=False),
        sa.Column("sigma_source", sa.Text(), nullable=True),
        sa.Column("sigma_sha256", sa.String(length=64), nullable=True),
        sa.Column("provenance", postgresql.JSONB(), nullable=False),
        sa.Column("mitre_techniques", postgresql.JSONB(), nullable=False),
        sa.Column("enabled", sa.Boolean(), nullable=False),
        sa.Column("published_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.CheckConstraint(
            "severity IN ('low', 'medium', 'high', 'critical')",
            name="ck_detection_versions_severity",
        ),
        sa.CheckConstraint(
            "source_type IN ('native', 'sigma')",
            name="ck_detection_versions_source_type",
        ),
        sa.ForeignKeyConstraint(["rule_id"], ["detection_rules.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("rule_id", "version", name="uq_detection_versions_rule_version"),
    )
    op.create_index(
        "ix_detection_versions_rule_enabled",
        "detection_versions",
        ["rule_id", "enabled"],
        unique=False,
    )
    op.create_index(
        "ix_detection_versions_published_at",
        "detection_versions",
        ["published_at"],
        unique=False,
    )

    op.create_table(
        "detection_tests",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("version_id", sa.Uuid(), nullable=False),
        sa.Column("name", sa.String(length=120), nullable=False),
        sa.Column("kind", sa.String(length=20), nullable=False),
        sa.Column("fixture_name", sa.String(length=160), nullable=False),
        sa.Column("expected", postgresql.JSONB(), nullable=False),
        sa.CheckConstraint(
            "kind IN ('positive', 'negative', 'boundary', 'duplicate', 'out_of_order', "
            "'missing_field', 'malformed', 'timezone', 'clock_skew')",
            name="ck_detection_tests_kind",
        ),
        sa.ForeignKeyConstraint(["version_id"], ["detection_versions.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("version_id", "name", name="uq_detection_tests_version_name"),
    )

    op.create_table(
        "alerts",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("rule_id", sa.Uuid(), nullable=False),
        sa.Column("detection_version_id", sa.Uuid(), nullable=False),
        sa.Column("dedupe_key", sa.String(length=255), nullable=False),
        sa.Column("group_key", sa.String(length=255), nullable=True),
        sa.Column("severity", sa.String(length=20), nullable=False),
        sa.Column("status", sa.String(length=20), nullable=False),
        sa.Column("title", sa.String(length=200), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("identity_name", sa.String(length=256), nullable=True),
        sa.Column("target_identity_name", sa.String(length=256), nullable=True),
        sa.Column("asset_name", sa.String(length=256), nullable=True),
        sa.Column("source_ip", sa.String(length=45), nullable=True),
        sa.Column("occurred_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("detected_at", sa.DateTime(timezone=True), nullable=False),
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
        sa.Column("mitre_techniques", postgresql.JSONB(), nullable=False),
        sa.Column("detail", postgresql.JSONB(), nullable=False),
        sa.CheckConstraint(
            "severity IN ('low', 'medium', 'high', 'critical')",
            name="ck_alerts_severity",
        ),
        sa.CheckConstraint(
            "status IN ('new', 'investigating', 'resolved', 'false_positive')",
            name="ck_alerts_status",
        ),
        sa.ForeignKeyConstraint(
            ["detection_version_id"], ["detection_versions.id"], ondelete="RESTRICT"
        ),
        sa.ForeignKeyConstraint(["rule_id"], ["detection_rules.id"], ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("dedupe_key", name="uq_alerts_dedupe_key"),
    )
    op.create_index("ix_alerts_status_created", "alerts", ["status", "created_at"], unique=False)
    op.create_index("ix_alerts_rule_created", "alerts", ["rule_id", "created_at"], unique=False)
    op.create_index(
        "ix_alerts_identity_created", "alerts", ["identity_name", "created_at"], unique=False
    )
    op.create_index("ix_alerts_asset_created", "alerts", ["asset_name", "created_at"], unique=False)

    op.create_table(
        "alert_evidence",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("alert_id", sa.Uuid(), nullable=False),
        sa.Column("normalized_event_id", sa.Uuid(), nullable=False),
        sa.Column("role", sa.String(length=20), nullable=False),
        sa.Column("summary", postgresql.JSONB(), nullable=False),
        sa.ForeignKeyConstraint(["alert_id"], ["alerts.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(
            ["normalized_event_id"], ["normalized_events.id"], ondelete="RESTRICT"
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "alert_id", "normalized_event_id", name="uq_alert_evidence_alert_event"
        ),
    )
    op.create_index("ix_alert_evidence_alert_id", "alert_evidence", ["alert_id"], unique=False)

    op.create_table(
        "alert_notes",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("alert_id", sa.Uuid(), nullable=False),
        sa.Column("author_id", sa.Uuid(), nullable=True),
        sa.Column("note", sa.Text(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.ForeignKeyConstraint(["alert_id"], ["alerts.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["author_id"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_alert_notes_alert_created", "alert_notes", ["alert_id", "created_at"], unique=False
    )

    op.create_table(
        "alert_feedback",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("alert_id", sa.Uuid(), nullable=False),
        sa.Column("analyst_id", sa.Uuid(), nullable=True),
        sa.Column("label", sa.String(length=30), nullable=False),
        sa.Column("reason", sa.Text(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.CheckConstraint(
            "label IN ('true_positive', 'false_positive', 'benign_true_positive', 'uncategorized')",
            name="ck_alert_feedback_label",
        ),
        sa.ForeignKeyConstraint(["alert_id"], ["alerts.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["analyst_id"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_alert_feedback_alert_created",
        "alert_feedback",
        ["alert_id", "created_at"],
        unique=False,
    )

    op.create_table(
        "detection_evaluations",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("rule_version_id", sa.Uuid(), nullable=False),
        sa.Column("replay_id", sa.String(length=64), nullable=False),
        sa.Column("result", sa.String(length=20), nullable=False),
        sa.Column("event_count", sa.Integer(), nullable=False),
        sa.Column("match_count", sa.Integer(), nullable=False),
        sa.Column("evidence_count", sa.Integer(), nullable=False),
        sa.Column("reason", sa.String(length=255), nullable=True),
        sa.Column("window_start", sa.DateTime(timezone=True), nullable=True),
        sa.Column("window_end", sa.DateTime(timezone=True), nullable=True),
        sa.Column("detail", postgresql.JSONB(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.CheckConstraint(
            "result IN ('matched', 'no_match', 'not_evaluable', 'suppressed')",
            name="ck_detection_evaluations_result",
        ),
        sa.ForeignKeyConstraint(["rule_version_id"], ["detection_versions.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "rule_version_id", "replay_id", name="uq_detection_evaluations_rule_replay"
        ),
    )
    op.create_index(
        "ix_detection_evaluations_replay", "detection_evaluations", ["replay_id"], unique=False
    )
    op.create_index(
        "ix_detection_evaluations_created", "detection_evaluations", ["created_at"], unique=False
    )

    permission_descriptions = {
        "rules.read": "Read detection rules and validations",
        "rules.write": "Create, version, validate, test, and change detection rules",
        "rules.replay": "Replay stored normalized events through detection rules",
        "alerts.read": "Read alerts and evidence",
        "alerts.feedback": "Update alert status and submit feedback",
    }
    op.bulk_insert(
        _permission_table(),
        [
            {
                "id": uuid.UUID(identifier),
                "name": name,
                "description": permission_descriptions[name],
            }
            for identifier, name in zip(_PERMISSION_IDS, permission_descriptions, strict=True)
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
            "permission_ids": [uuid.UUID(value) for value in _PERMISSION_IDS],
        },
    )
    op.get_bind().execute(
        sa.text(
            """
            INSERT INTO role_permissions (role_id, permission_id)
            SELECT r.id, p.id
            FROM roles r
            CROSS JOIN permissions p
            WHERE r.id IN :role_ids
              AND p.name IN ('rules.read', 'alerts.read', 'alerts.feedback')
            ON CONFLICT DO NOTHING
            """
        ).bindparams(sa.bindparam("role_ids", expanding=True)),
        {"role_ids": [uuid.UUID(value) for value in _ANALYST_ROLE_IDS]},
    )
    op.get_bind().execute(
        sa.text(
            """
            INSERT INTO role_permissions (role_id, permission_id)
            SELECT r.id, p.id
            FROM roles r
            CROSS JOIN permissions p
            WHERE r.id IN :role_ids
              AND p.name IN ('rules.read', 'alerts.read')
            ON CONFLICT DO NOTHING
            """
        ).bindparams(sa.bindparam("role_ids", expanding=True)),
        {"role_ids": [uuid.UUID(value) for value in _VIEWER_ROLE_IDS]},
    )

    published_at = datetime.now(UTC)
    provenance = {
        "origin": "kerbsentra_builtin_catalog",
        "source_attribution": "KERBSENTRA detection engineering",
        "fixture_data_class": "synthetic_fixture",
        "license_note": "Built-in rules are authored for this repository.",
    }
    rule_rows: list[dict[str, Any]] = []
    version_rows: list[dict[str, Any]] = []
    test_rows: list[dict[str, Any]] = []
    version_ids: dict[str, uuid.UUID] = {}
    test_index = 0

    for index, rule in enumerate(_RULES, start=1):
        key = rule["key"]
        rule_id = uuid.UUID(f"31000000-0000-4000-8000-{index:012d}")
        version_id = uuid.UUID(f"32000000-0000-4000-8000-{index:012d}")
        version_ids[key] = version_id
        rule_rows.append(
            {
                "id": rule_id,
                "key": key,
                "title": rule["title"],
                "description": rule["description"],
                "status": "active",
            }
        )
        version_rows.append(
            {
                "id": version_id,
                "rule_id": rule_id,
                "version": "1.0.0",
                "severity": rule["severity"],
                "rationale": rule["rationale"],
                "false_positive_notes": rule["false_positive_notes"],
                "source_type": "native",
                "definition": rule["definition"],
                "sigma_source": None,
                "sigma_sha256": None,
                "provenance": provenance,
                "mitre_techniques": rule["mitre"],
                "enabled": True,
                "published_at": published_at,
            }
        )
        for kind, expected in (
            ("positive", {"alert": True}),
            ("negative", {"alert": False}),
        ):
            test_index += 1
            test_rows.append(
                {
                    "id": uuid.UUID(f"33000000-0000-4000-8000-{test_index:012d}"),
                    "version_id": version_id,
                    "name": f"{key}_{kind}",
                    "kind": kind,
                    "fixture_name": f"{key}.{kind}",
                    "expected": expected,
                }
            )

    for key, name, kind, fixture_name, expected in _EXTRA_TESTS:
        test_index += 1
        test_rows.append(
            {
                "id": uuid.UUID(f"33000000-0000-4000-8000-{test_index:012d}"),
                "version_id": version_ids[key],
                "name": name,
                "kind": kind,
                "fixture_name": fixture_name,
                "expected": expected,
            }
        )

    op.bulk_insert(_detection_rule_table(), rule_rows)
    op.bulk_insert(_detection_version_table(), version_rows)
    op.bulk_insert(_detection_test_table(), test_rows)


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
    op.drop_index("ix_detection_evaluations_created", table_name="detection_evaluations")
    op.drop_index("ix_detection_evaluations_replay", table_name="detection_evaluations")
    op.drop_table("detection_evaluations")
    op.drop_index("ix_alert_feedback_alert_created", table_name="alert_feedback")
    op.drop_table("alert_feedback")
    op.drop_index("ix_alert_notes_alert_created", table_name="alert_notes")
    op.drop_table("alert_notes")
    op.drop_index("ix_alert_evidence_alert_id", table_name="alert_evidence")
    op.drop_table("alert_evidence")
    op.drop_index("ix_alerts_asset_created", table_name="alerts")
    op.drop_index("ix_alerts_identity_created", table_name="alerts")
    op.drop_index("ix_alerts_rule_created", table_name="alerts")
    op.drop_index("ix_alerts_status_created", table_name="alerts")
    op.drop_table("alerts")
    op.drop_table("detection_tests")
    op.drop_index("ix_detection_versions_published_at", table_name="detection_versions")
    op.drop_index("ix_detection_versions_rule_enabled", table_name="detection_versions")
    op.drop_table("detection_versions")
    op.drop_index("ix_detection_rules_status_key", table_name="detection_rules")
    op.drop_table("detection_rules")
