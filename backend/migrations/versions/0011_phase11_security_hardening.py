from __future__ import annotations

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "0011_phase11_security_hardening"
down_revision = "0010_phase10_workbench"
branch_labels = None
depends_on = None

_JSONB = postgresql.JSONB(astext_type=sa.Text())


def _now(column: str = "created_at") -> sa.Column:
    return sa.Column(
        column,
        sa.DateTime(timezone=True),
        nullable=False,
        server_default=sa.text("now()"),
    )


def upgrade() -> None:
    op.add_column(
        "users",
        sa.Column(
            "mfa_required",
            sa.Boolean(),
            server_default=sa.false(),
            nullable=False,
        ),
    )
    op.add_column("users", sa.Column("mfa_disabled_at", sa.DateTime(timezone=True), nullable=True))
    op.create_table(
        "mfa_credentials",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("method", sa.String(length=16), nullable=False),
        sa.Column("status", sa.String(length=16), nullable=False),
        sa.Column("encrypted_secret", sa.String(length=255), nullable=False),
        sa.Column("secret_ref", sa.String(length=128), nullable=False),
        sa.Column("metadata", _JSONB, nullable=False),
        _now("created_at"),
        _now("updated_at"),
        sa.Column("last_used_at", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint("method = 'totp'", name="ck_mfa_credentials_method"),
        sa.CheckConstraint(
            "status IN ('pending', 'active', 'disabled')",
            name="ck_mfa_credentials_status",
        ),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("user_id", name="uq_mfa_credentials_user_id"),
    )
    op.create_table(
        "mfa_recovery_codes",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("code_hash", sa.String(length=64), nullable=False),
        _now("created_at"),
        sa.Column("used_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("code_hash", name="uq_mfa_recovery_codes_code_hash"),
    )
    op.create_index(
        "ix_mfa_recovery_codes_user_id",
        "mfa_recovery_codes",
        ["user_id"],
        unique=False,
    )
    op.drop_constraint("ck_audit_logs_actor_type", "audit_logs", type_="check")
    op.create_check_constraint(
        "ck_audit_logs_actor_type",
        "audit_logs",
        "actor_type IN ('user', 'collector', 'system', 'anonymous')",
    )


def downgrade() -> None:
    op.drop_constraint("ck_audit_logs_actor_type", "audit_logs", type_="check")
    op.create_check_constraint(
        "ck_audit_logs_actor_type",
        "audit_logs",
        "actor_type IN ('user', 'collector', 'system')",
    )
    op.drop_index("ix_mfa_recovery_codes_user_id", table_name="mfa_recovery_codes")
    op.drop_table("mfa_recovery_codes")
    op.drop_table("mfa_credentials")
    op.drop_column("users", "mfa_disabled_at")
    op.drop_column("users", "mfa_required")
