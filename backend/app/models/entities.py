from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Column,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Table,
    Text,
    UniqueConstraint,
    Uuid,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import INET, JSONB
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


class Base(DeclarativeBase):
    pass


user_roles = Table(
    "user_roles",
    Base.metadata,
    Column(
        "user_id",
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        primary_key=True,
    ),
    Column(
        "role_id",
        Uuid(as_uuid=True),
        ForeignKey("roles.id", ondelete="CASCADE"),
        primary_key=True,
    ),
    Column("created_at", DateTime(timezone=True), nullable=False, server_default=func.now()),
    UniqueConstraint("user_id", "role_id", name="uq_user_roles_user_role"),
)

role_permissions = Table(
    "role_permissions",
    Base.metadata,
    Column(
        "role_id",
        Uuid(as_uuid=True),
        ForeignKey("roles.id", ondelete="CASCADE"),
        primary_key=True,
    ),
    Column(
        "permission_id",
        Uuid(as_uuid=True),
        ForeignKey("permissions.id", ondelete="CASCADE"),
        primary_key=True,
    ),
    Column("created_at", DateTime(timezone=True), nullable=False, server_default=func.now()),
    UniqueConstraint("role_id", "permission_id", name="uq_role_permissions_role_permission"),
)


class User(Base):
    __tablename__ = "users"
    __table_args__ = (CheckConstraint("email = lower(email)", name="ck_users_email_lowercase"),)

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    email: Mapped[str] = mapped_column(String(320), nullable=False, unique=True, index=True)
    display_name: Mapped[str] = mapped_column(String(128), nullable=False)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    mfa_enabled: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    mfa_required: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    mfa_disabled_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    disabled_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
        onupdate=func.now(),
    )

    roles: Mapped[list[Role]] = relationship(
        secondary=user_roles,
        back_populates="users",
        lazy="selectin",
    )


class Role(Base):
    __tablename__ = "roles"

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    name: Mapped[str] = mapped_column(String(80), nullable=False, unique=True, index=True)
    description: Mapped[str | None] = mapped_column(String(255), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
        onupdate=func.now(),
    )

    users: Mapped[list[User]] = relationship(
        secondary=user_roles,
        back_populates="roles",
        lazy="selectin",
    )
    permissions: Mapped[list[Permission]] = relationship(
        secondary=role_permissions,
        back_populates="roles",
        lazy="selectin",
    )


class Permission(Base):
    __tablename__ = "permissions"

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    name: Mapped[str] = mapped_column(String(80), nullable=False, unique=True, index=True)
    description: Mapped[str | None] = mapped_column(String(255), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )

    roles: Mapped[list[Role]] = relationship(
        secondary=role_permissions,
        back_populates="permissions",
        lazy="selectin",
    )


class AuthSession(Base):
    __tablename__ = "sessions"
    __table_args__ = (
        Index("ix_sessions_family_revoked", "family_id", "revoked_at"),
        Index("ix_sessions_user_revoked", "user_id", "revoked_at"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    refresh_token_hash: Mapped[str] = mapped_column(
        String(64), nullable=False, unique=True, index=True
    )
    csrf_token_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    family_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), nullable=False, index=True)
    replaced_by_session_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("sessions.id", ondelete="SET NULL"),
        nullable=True,
    )
    ip_address: Mapped[str | None] = mapped_column(String(45), nullable=True)
    user_agent: Mapped[str | None] = mapped_column(String(512), nullable=True)
    expires_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, index=True
    )
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    reuse_detected_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    last_used_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )


class AuditLog(Base):
    __tablename__ = "audit_logs"
    __table_args__ = (
        CheckConstraint(
            "actor_type IN ('user', 'collector', 'system')",
            name="ck_audit_logs_actor_type",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    actor_user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    actor_type: Mapped[str] = mapped_column(String(20), nullable=False)
    action: Mapped[str] = mapped_column(String(100), nullable=False, index=True)
    target_type: Mapped[str | None] = mapped_column(String(80), nullable=True)
    target_id: Mapped[uuid.UUID | None] = mapped_column(Uuid(as_uuid=True), nullable=True)
    source_ip: Mapped[str | None] = mapped_column(String(45), nullable=True)
    request_id: Mapped[str | None] = mapped_column(String(128), nullable=True)
    context: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False, default=dict)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now(), index=True
    )


class EventSource(Base):
    __tablename__ = "event_sources"
    __table_args__ = (
        CheckConstraint(
            "source_type IN ('windows_event_log', 'sysmon', 'wazuh')",
            name="ck_event_sources_type",
        ),
        CheckConstraint(
            "data_class IN ('lab_live', 'synthetic_fixture', 'demo')",
            name="ck_event_sources_data_class",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    name: Mapped[str] = mapped_column(String(128), nullable=False, unique=True, index=True)
    source_type: Mapped[str] = mapped_column(String(40), nullable=False)
    data_class: Mapped[str] = mapped_column(String(24), nullable=False)
    enabled: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
        onupdate=func.now(),
    )


class RawEvent(Base):
    __tablename__ = "raw_events"
    __table_args__ = (
        CheckConstraint(
            "parse_status IN ('accepted', 'duplicate', 'malformed')",
            name="ck_raw_events_parse_status",
        ),
        CheckConstraint(
            "data_class IN ('lab_live', 'synthetic_fixture', 'demo')",
            name="ck_raw_events_data_class",
        ),
        UniqueConstraint("event_source_id", "idempotency_key", name="uq_raw_events_source_key"),
        Index("ix_raw_events_source_received", "event_source_id", "received_at"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    event_source_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("event_sources.id", ondelete="CASCADE"),
        nullable=False,
    )
    received_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    source_timestamp: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    payload: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False)
    payload_sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    idempotency_key: Mapped[str] = mapped_column(String(255), nullable=False)
    data_class: Mapped[str] = mapped_column(String(24), nullable=False)
    parse_status: Mapped[str] = mapped_column(String(20), nullable=False)


class NormalizedEvent(Base):
    __tablename__ = "normalized_events"
    __table_args__ = (
        CheckConstraint(
            "outcome IN ('success', 'failure', 'unknown')",
            name="ck_normalized_events_outcome",
        ),
        CheckConstraint(
            "data_class IN ('lab_live', 'synthetic_fixture', 'demo')",
            name="ck_normalized_events_data_class",
        ),
        Index("ix_normalized_events_occurred_at", "occurred_at"),
        Index("ix_normalized_events_identity_occurred", "identity_name", "occurred_at"),
        Index("ix_normalized_events_asset_occurred", "asset_name", "occurred_at"),
        Index("ix_normalized_events_source_ip_occurred", "source_ip", "occurred_at"),
        Index("ix_normalized_events_code_occurred", "event_code", "occurred_at"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    raw_event_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("raw_events.id", ondelete="CASCADE"),
        nullable=False,
        unique=True,
    )
    event_source_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("event_sources.id", ondelete="CASCADE"),
        nullable=False,
    )
    occurred_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    ingested_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    clock_skew_seconds: Mapped[float | None] = mapped_column(Float, nullable=True)
    provider: Mapped[str] = mapped_column(String(40), nullable=False)
    event_code: Mapped[str] = mapped_column(String(64), nullable=False)
    action: Mapped[str] = mapped_column(String(80), nullable=False)
    outcome: Mapped[str] = mapped_column(String(20), nullable=False)
    identity_name: Mapped[str | None] = mapped_column(String(256), nullable=True)
    target_identity_name: Mapped[str | None] = mapped_column(String(256), nullable=True)
    asset_name: Mapped[str | None] = mapped_column(String(256), nullable=True)
    source_ip: Mapped[str | None] = mapped_column(INET, nullable=True)
    session_ref: Mapped[str | None] = mapped_column(String(256), nullable=True)
    mitre_technique: Mapped[str | None] = mapped_column(String(64), nullable=True)
    attributes: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False, default=dict)
    data_class: Mapped[str] = mapped_column(String(24), nullable=False)
    identity_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("identities.id", ondelete="SET NULL"), nullable=True
    )
    target_identity_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("identities.id", ondelete="SET NULL"), nullable=True
    )
    asset_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("assets.id", ondelete="SET NULL"), nullable=True
    )


class TelemetryHealth(Base):
    __tablename__ = "telemetry_health"
    __table_args__ = (
        CheckConstraint(
            "status IN ('active', 'degraded', 'no_data')",
            name="ck_telemetry_health_status",
        ),
        Index("ix_telemetry_health_source_checked", "event_source_id", "checked_at"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    event_source_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("event_sources.id", ondelete="CASCADE"),
        nullable=False,
    )
    checked_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    status: Mapped[str] = mapped_column(String(20), nullable=False)
    last_event_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    lag_seconds: Mapped[float | None] = mapped_column(Float, nullable=True)
    clock_skew_seconds: Mapped[float | None] = mapped_column(Float, nullable=True)
    events_received: Mapped[int] = mapped_column(nullable=False, default=0)
    detail: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False, default=dict)


class LabAuthorization(Base):
    __tablename__ = "lab_authorizations"
    __table_args__ = (
        CheckConstraint(
            "status IN ('active', 'expired', 'revoked')", name="ck_lab_authorizations_status"
        ),
        CheckConstraint("expires_at > starts_at", name="ck_lab_authorizations_window"),
        Index("ix_lab_authorizations_status_expires", "status", "expires_at"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    lab_name: Mapped[str] = mapped_column(String(128), nullable=False)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="active")
    scope: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False, default=dict)
    authorized_by: Mapped[str] = mapped_column(String(256), nullable=False)
    approved_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    starts_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
        onupdate=func.now(),
    )


class IntegrationStatus(Base):
    __tablename__ = "integration_statuses"
    __table_args__ = (
        CheckConstraint("kind IN ('wazuh', 'directory')", name="ck_integration_statuses_kind"),
        CheckConstraint(
            "mode IN ('fixture', 'live', 'disabled', 'blocked')",
            name="ck_integration_statuses_mode",
        ),
        CheckConstraint(
            "status IN ('connected', 'degraded', 'disconnected', 'blocked', "
            "'not_configured', 'fixture')",
            name="ck_integration_statuses_status",
        ),
        UniqueConstraint("name", name="uq_integration_statuses_name"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    name: Mapped[str] = mapped_column(String(64), nullable=False)
    kind: Mapped[str] = mapped_column(String(20), nullable=False)
    mode: Mapped[str] = mapped_column(String(20), nullable=False)
    status: Mapped[str] = mapped_column(String(24), nullable=False)
    endpoint: Mapped[str | None] = mapped_column(String(512), nullable=True)
    secret_ref: Mapped[str | None] = mapped_column(String(128), nullable=True)
    api_version: Mapped[str | None] = mapped_column(String(32), nullable=True)
    validation_status: Mapped[str | None] = mapped_column(String(64), nullable=True)
    last_validated_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    last_sync_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    last_success_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    last_error_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    last_error_code: Mapped[str | None] = mapped_column(String(100), nullable=True)
    last_error_detail: Mapped[str | None] = mapped_column(Text, nullable=True)
    counts: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False, default=dict)
    detail: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False, default=dict)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
        onupdate=func.now(),
    )


class Identity(Base):
    __tablename__ = "identities"
    __table_args__ = (
        CheckConstraint(
            "source IN ('active_directory', 'windows_event', 'sysmon', 'wazuh', "
            "'event_observation')",
            name="ck_identities_source",
        ),
        CheckConstraint(
            "kind IN ('user', 'privileged_user', 'service_account', 'computer', 'decoy')",
            name="ck_identities_kind",
        ),
        CheckConstraint(
            "data_class IN ('lab_live', 'synthetic_fixture', 'demo')",
            name="ck_identities_data_class",
        ),
        CheckConstraint(
            "kind != 'decoy' OR lab_authorization_id IS NOT NULL",
            name="ck_identities_decoy_authorization",
        ),
        UniqueConstraint("source", "object_guid", name="uq_identities_source_guid"),
        UniqueConstraint("source", "normalized_name", name="uq_identities_source_name"),
        Index("ix_identities_source_last_seen", "source", "last_seen_at"),
        Index("ix_identities_kind_last_seen", "kind", "last_seen_at"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    source: Mapped[str] = mapped_column(String(32), nullable=False)
    kind: Mapped[str] = mapped_column(String(24), nullable=False, default="user")
    object_guid: Mapped[str | None] = mapped_column(String(128), nullable=True)
    normalized_name: Mapped[str] = mapped_column(String(256), nullable=False)
    sam_account_name: Mapped[str | None] = mapped_column(String(128), nullable=True)
    user_principal_name: Mapped[str | None] = mapped_column(String(320), nullable=True)
    sid: Mapped[str | None] = mapped_column(String(128), nullable=True)
    display_name: Mapped[str | None] = mapped_column(String(256), nullable=True)
    email: Mapped[str | None] = mapped_column(String(320), nullable=True)
    enabled: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    privilege_tier: Mapped[str | None] = mapped_column(String(32), nullable=True)
    last_logon_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    password_last_set_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    when_created: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    data_class: Mapped[str] = mapped_column(String(24), nullable=False)
    directory_synced: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    lab_authorization_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("lab_authorizations.id", ondelete="SET NULL"),
        nullable=True,
    )
    last_seen_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    observation_count: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    attributes: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False, default=dict)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
        onupdate=func.now(),
    )


class Asset(Base):
    __tablename__ = "assets"
    __table_args__ = (
        CheckConstraint(
            "source IN ('active_directory', 'windows_event', 'sysmon', 'wazuh', "
            "'event_observation')",
            name="ck_assets_source",
        ),
        CheckConstraint(
            "asset_type IN ('workstation', 'server', 'domain_controller', 'unknown')",
            name="ck_assets_type",
        ),
        CheckConstraint(
            "criticality IN ('unknown', 'low', 'medium', 'high', 'critical')",
            name="ck_assets_criticality",
        ),
        CheckConstraint(
            "data_class IN ('lab_live', 'synthetic_fixture', 'demo')",
            name="ck_assets_data_class",
        ),
        UniqueConstraint("source", "object_guid", name="uq_assets_source_guid"),
        UniqueConstraint("source", "normalized_name", name="uq_assets_source_name"),
        Index("ix_assets_source_last_seen", "source", "last_seen_at"),
        Index("ix_assets_type_last_seen", "asset_type", "last_seen_at"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    source: Mapped[str] = mapped_column(String(32), nullable=False)
    asset_type: Mapped[str] = mapped_column(String(24), nullable=False, default="unknown")
    object_guid: Mapped[str | None] = mapped_column(String(128), nullable=True)
    normalized_name: Mapped[str] = mapped_column(String(256), nullable=False)
    hostname: Mapped[str | None] = mapped_column(String(256), nullable=True)
    fqdn: Mapped[str | None] = mapped_column(String(320), nullable=True)
    ip_addresses: Mapped[list[Any]] = mapped_column(JSONB, nullable=False, default=list)
    operating_system: Mapped[str | None] = mapped_column(String(256), nullable=True)
    domain: Mapped[str | None] = mapped_column(String(256), nullable=True)
    criticality: Mapped[str] = mapped_column(String(20), nullable=False, default="unknown")
    data_class: Mapped[str] = mapped_column(String(24), nullable=False)
    directory_synced: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    last_seen_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    observation_count: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    attributes: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False, default=dict)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
        onupdate=func.now(),
    )


class DetectionRule(Base):
    __tablename__ = "detection_rules"
    __table_args__ = (
        CheckConstraint(
            "status IN ('draft', 'active', 'disabled')",
            name="ck_detection_rules_status",
        ),
        UniqueConstraint("key", name="uq_detection_rules_key"),
        Index("ix_detection_rules_status_key", "status", "key"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    key: Mapped[str] = mapped_column(String(80), nullable=False)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="draft")
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
        onupdate=func.now(),
    )

    versions: Mapped[list[DetectionVersion]] = relationship(
        back_populates="rule",
        cascade="all, delete-orphan",
        lazy="selectin",
    )
    alerts: Mapped[list[Alert]] = relationship(back_populates="rule")


class DetectionVersion(Base):
    __tablename__ = "detection_versions"
    __table_args__ = (
        CheckConstraint(
            "severity IN ('low', 'medium', 'high', 'critical')",
            name="ck_detection_versions_severity",
        ),
        CheckConstraint(
            "source_type IN ('native', 'sigma')",
            name="ck_detection_versions_source_type",
        ),
        UniqueConstraint("rule_id", "version", name="uq_detection_versions_rule_version"),
        Index("ix_detection_versions_rule_enabled", "rule_id", "enabled"),
        Index("ix_detection_versions_published_at", "published_at"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    rule_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("detection_rules.id", ondelete="CASCADE"),
        nullable=False,
    )
    version: Mapped[str] = mapped_column(String(20), nullable=False)
    severity: Mapped[str] = mapped_column(String(20), nullable=False)
    rationale: Mapped[str] = mapped_column(Text, nullable=False)
    false_positive_notes: Mapped[str] = mapped_column(Text, nullable=False)
    source_type: Mapped[str] = mapped_column(String(20), nullable=False)
    definition: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False)
    sigma_source: Mapped[str | None] = mapped_column(Text, nullable=True)
    sigma_sha256: Mapped[str | None] = mapped_column(String(64), nullable=True)
    provenance: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False)
    mitre_techniques: Mapped[list[dict[str, Any]]] = mapped_column(JSONB, nullable=False)
    enabled: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    published_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )

    rule: Mapped[DetectionRule] = relationship(back_populates="versions")
    tests: Mapped[list[DetectionTest]] = relationship(
        back_populates="version",
        cascade="all, delete-orphan",
        lazy="selectin",
    )
    alerts: Mapped[list[Alert]] = relationship(back_populates="version")
    evaluations: Mapped[list[DetectionEvaluation]] = relationship(back_populates="version")


class DetectionTest(Base):
    __tablename__ = "detection_tests"
    __table_args__ = (
        CheckConstraint(
            "kind IN ('positive', 'negative', 'boundary', 'duplicate', 'out_of_order', "
            "'missing_field', 'malformed', 'timezone', 'clock_skew')",
            name="ck_detection_tests_kind",
        ),
        UniqueConstraint("version_id", "name", name="uq_detection_tests_version_name"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    version_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("detection_versions.id", ondelete="CASCADE"),
        nullable=False,
    )
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    kind: Mapped[str] = mapped_column(String(20), nullable=False)
    fixture_name: Mapped[str] = mapped_column(String(160), nullable=False)
    expected: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False)

    version: Mapped[DetectionVersion] = relationship(back_populates="tests")


class Alert(Base):
    __tablename__ = "alerts"
    __table_args__ = (
        CheckConstraint(
            "severity IN ('low', 'medium', 'high', 'critical')",
            name="ck_alerts_severity",
        ),
        CheckConstraint(
            "status IN ('new', 'investigating', 'resolved', 'false_positive')",
            name="ck_alerts_status",
        ),
        UniqueConstraint("dedupe_key", name="uq_alerts_dedupe_key"),
        Index("ix_alerts_status_created", "status", "created_at"),
        Index("ix_alerts_rule_created", "rule_id", "created_at"),
        Index("ix_alerts_identity_created", "identity_name", "created_at"),
        Index("ix_alerts_asset_created", "asset_name", "created_at"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    rule_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("detection_rules.id", ondelete="RESTRICT"),
        nullable=False,
    )
    detection_version_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("detection_versions.id", ondelete="RESTRICT"),
        nullable=False,
    )
    dedupe_key: Mapped[str] = mapped_column(String(255), nullable=False)
    group_key: Mapped[str | None] = mapped_column(String(255), nullable=True)
    severity: Mapped[str] = mapped_column(String(20), nullable=False)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="new")
    assigned_to: Mapped[str | None] = mapped_column(String(256), nullable=True)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    identity_name: Mapped[str | None] = mapped_column(String(256), nullable=True)
    target_identity_name: Mapped[str | None] = mapped_column(String(256), nullable=True)
    asset_name: Mapped[str | None] = mapped_column(String(256), nullable=True)
    source_ip: Mapped[str | None] = mapped_column(String(45), nullable=True)
    occurred_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    detected_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
        onupdate=func.now(),
    )
    mitre_techniques: Mapped[list[dict[str, Any]]] = mapped_column(JSONB, nullable=False)
    detail: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False)
    identity_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("identities.id", ondelete="SET NULL"), nullable=True
    )
    target_identity_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("identities.id", ondelete="SET NULL"), nullable=True
    )
    asset_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("assets.id", ondelete="SET NULL"), nullable=True
    )

    rule: Mapped[DetectionRule] = relationship(back_populates="alerts")
    version: Mapped[DetectionVersion] = relationship(back_populates="alerts")
    evidence: Mapped[list[AlertEvidence]] = relationship(
        back_populates="alert",
        cascade="all, delete-orphan",
        lazy="selectin",
    )
    notes: Mapped[list[AlertNote]] = relationship(
        back_populates="alert",
        cascade="all, delete-orphan",
    )
    feedback: Mapped[list[AlertFeedback]] = relationship(
        back_populates="alert",
        cascade="all, delete-orphan",
    )


class AlertEvidence(Base):
    __tablename__ = "alert_evidence"
    __table_args__ = (
        UniqueConstraint("alert_id", "normalized_event_id", name="uq_alert_evidence_alert_event"),
        Index("ix_alert_evidence_alert_id", "alert_id"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    alert_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("alerts.id", ondelete="CASCADE"),
        nullable=False,
    )
    normalized_event_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("normalized_events.id", ondelete="RESTRICT"),
        nullable=False,
    )
    role: Mapped[str] = mapped_column(String(20), nullable=False)
    summary: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False)

    alert: Mapped[Alert] = relationship(back_populates="evidence")
    event: Mapped[NormalizedEvent] = relationship()


class AlertNote(Base):
    __tablename__ = "alert_notes"
    __table_args__ = (Index("ix_alert_notes_alert_created", "alert_id", "created_at"),)

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    alert_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("alerts.id", ondelete="CASCADE"),
        nullable=False,
    )
    author_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    note: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )

    alert: Mapped[Alert] = relationship(back_populates="notes")
    author: Mapped[User | None] = relationship()


class AlertFeedback(Base):
    __tablename__ = "alert_feedback"
    __table_args__ = (
        CheckConstraint(
            "label IN ('true_positive', 'false_positive', 'benign_true_positive', 'uncategorized')",
            name="ck_alert_feedback_label",
        ),
        Index("ix_alert_feedback_alert_created", "alert_id", "created_at"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    alert_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("alerts.id", ondelete="CASCADE"),
        nullable=False,
    )
    analyst_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    label: Mapped[str] = mapped_column(String(30), nullable=False)
    reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )

    alert: Mapped[Alert] = relationship(back_populates="feedback")
    analyst: Mapped[User | None] = relationship()


class DetectionEvaluation(Base):
    __tablename__ = "detection_evaluations"
    __table_args__ = (
        CheckConstraint(
            "result IN ('matched', 'no_match', 'not_evaluable', 'suppressed')",
            name="ck_detection_evaluations_result",
        ),
        UniqueConstraint(
            "rule_version_id", "replay_id", name="uq_detection_evaluations_rule_replay"
        ),
        Index("ix_detection_evaluations_replay", "replay_id"),
        Index("ix_detection_evaluations_created", "created_at"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    rule_version_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("detection_versions.id", ondelete="CASCADE"),
        nullable=False,
    )
    replay_id: Mapped[str] = mapped_column(String(64), nullable=False)
    result: Mapped[str] = mapped_column(String(20), nullable=False)
    event_count: Mapped[int] = mapped_column(nullable=False, default=0)
    match_count: Mapped[int] = mapped_column(nullable=False, default=0)
    evidence_count: Mapped[int] = mapped_column(nullable=False, default=0)
    reason: Mapped[str | None] = mapped_column(String(255), nullable=True)
    window_start: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    window_end: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    detail: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )

    version: Mapped[DetectionVersion] = relationship(back_populates="evaluations")


class IdentityRiskSnapshot(Base):
    __tablename__ = "identity_risk_snapshots"
    __table_args__ = (
        CheckConstraint(
            "status IN ('observed', 'potential', 'unknown', 'insufficient_telemetry')",
            name="ck_identity_risk_snapshots_status",
        ),
        CheckConstraint(
            "sufficiency IN ('insufficient', 'limited', 'moderate', 'strong')",
            name="ck_identity_risk_snapshots_sufficiency",
        ),
        CheckConstraint("score >= 0 AND score <= 100", name="ck_identity_risk_snapshots_score"),
        CheckConstraint(
            "data_class IN ('lab_live', 'synthetic_fixture', 'demo')",
            name="ck_identity_risk_snapshots_data_class",
        ),
        UniqueConstraint("dedupe_key", name="uq_identity_risk_snapshots_dedupe"),
        Index("ix_identity_risk_snapshots_identity_calc", "identity_id", "calculated_at"),
        Index("ix_identity_risk_snapshots_category_calc", "category", "calculated_at"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    identity_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("identities.id", ondelete="CASCADE"),
        nullable=False,
    )
    dedupe_key: Mapped[str] = mapped_column(String(255), nullable=False)
    score: Mapped[int] = mapped_column(Integer, nullable=False)
    category: Mapped[str] = mapped_column(String(20), nullable=False)
    status: Mapped[str] = mapped_column(String(24), nullable=False)
    sufficiency: Mapped[str] = mapped_column(String(20), nullable=False)
    calculation_version: Mapped[str] = mapped_column(String(40), nullable=False)
    config_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    window_start: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    window_end: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    evidence_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    data_class: Mapped[str] = mapped_column(String(24), nullable=False)
    calculated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )

    indicators: Mapped[list[IdentityRiskIndicator]] = relationship(
        back_populates="snapshot",
        cascade="all, delete-orphan",
        lazy="selectin",
    )


class IdentityRiskIndicator(Base):
    __tablename__ = "identity_risk_indicators"
    __table_args__ = (
        UniqueConstraint("snapshot_id", "key", name="uq_identity_risk_indicators_snapshot_key"),
        Index("ix_identity_risk_indicators_snapshot", "snapshot_id"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    snapshot_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("identity_risk_snapshots.id", ondelete="CASCADE"),
        nullable=False,
    )
    key: Mapped[str] = mapped_column(String(64), nullable=False)
    label: Mapped[str] = mapped_column(String(120), nullable=False)
    contribution: Mapped[int] = mapped_column(Integer, nullable=False)
    reason: Mapped[str] = mapped_column(Text, nullable=False)
    evidence: Mapped[list[dict[str, Any]]] = mapped_column(JSONB, nullable=False, default=list)
    observation_kind: Mapped[str] = mapped_column(String(20), nullable=False, default="observed")

    snapshot: Mapped[IdentityRiskSnapshot] = relationship(back_populates="indicators")


class Correlation(Base):
    __tablename__ = "correlations"
    __table_args__ = (
        CheckConstraint("basis IN ('observed', 'inferred')", name="ck_correlations_basis"),
        CheckConstraint("strength IN ('low', 'moderate', 'high')", name="ck_correlations_strength"),
        CheckConstraint(
            "data_class IN ('lab_live', 'synthetic_fixture', 'demo')",
            name="ck_correlations_data_class",
        ),
        UniqueConstraint("dedupe_key", name="uq_correlations_dedupe"),
        Index("ix_correlations_identity_created", "identity_id", "created_at"),
        Index("ix_correlations_asset_created", "asset_id", "created_at"),
        Index("ix_correlations_window", "window_start", "window_end"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    dedupe_key: Mapped[str] = mapped_column(String(255), nullable=False)
    rule_id: Mapped[str] = mapped_column(String(64), nullable=False)
    rule_version: Mapped[str] = mapped_column(String(20), nullable=False)
    basis: Mapped[str] = mapped_column(String(20), nullable=False)
    strength: Mapped[str] = mapped_column(String(20), nullable=False)
    identity_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("identities.id", ondelete="SET NULL"), nullable=True
    )
    target_identity_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("identities.id", ondelete="SET NULL"), nullable=True
    )
    asset_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("assets.id", ondelete="SET NULL"), nullable=True
    )
    window_start: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    window_end: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    identifiers: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False, default=dict)
    summary: Mapped[str] = mapped_column(Text, nullable=False)
    evidence_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    data_class: Mapped[str] = mapped_column(String(24), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )

    evidence: Mapped[list[CorrelationEvidence]] = relationship(
        back_populates="correlation",
        cascade="all, delete-orphan",
        lazy="selectin",
    )


class CorrelationEvidence(Base):
    __tablename__ = "correlation_evidence"
    __table_args__ = (
        CheckConstraint(
            "record_type IN ('event', 'alert', 'identity', 'asset', 'privilege_observation')",
            name="ck_correlation_evidence_record_type",
        ),
        UniqueConstraint(
            "correlation_id", "record_type", "record_id", name="uq_correlation_evidence_record"
        ),
        Index("ix_correlation_evidence_record", "record_type", "record_id"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    correlation_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("correlations.id", ondelete="CASCADE"),
        nullable=False,
    )
    record_type: Mapped[str] = mapped_column(String(24), nullable=False)
    record_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), nullable=False)
    role: Mapped[str] = mapped_column(String(40), nullable=False)
    summary: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False, default=dict)

    correlation: Mapped[Correlation] = relationship(back_populates="evidence")


class IdentityPrivilegeObservation(Base):
    __tablename__ = "identity_privilege_observations"
    __table_args__ = (
        CheckConstraint(
            "observation_type IN ('privilege_change', 'group_membership', 'privilege_context')",
            name="ck_identity_privilege_observations_type",
        ),
        CheckConstraint("source_type IN ('event', 'alert')", name="ck_identity_privilege_source"),
        CheckConstraint(
            "data_class IN ('lab_live', 'synthetic_fixture', 'demo')",
            name="ck_identity_privilege_data_class",
        ),
        UniqueConstraint(
            "source_type", "source_id", "observation_type", name="uq_identity_privilege_source"
        ),
        Index("ix_identity_privilege_identity_observed", "identity_id", "observed_at"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    identity_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("identities.id", ondelete="CASCADE"),
        nullable=False,
    )
    target_identity_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("identities.id", ondelete="SET NULL"), nullable=True
    )
    observation_type: Mapped[str] = mapped_column(String(32), nullable=False)
    source_type: Mapped[str] = mapped_column(String(16), nullable=False)
    source_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), nullable=False)
    observed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    detail: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False, default=dict)
    data_class: Mapped[str] = mapped_column(String(24), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )

    identity: Mapped[Identity] = relationship(foreign_keys=[identity_id])


class IdentityBaseline(Base):
    __tablename__ = "identity_baselines"
    __table_args__ = (
        CheckConstraint(
            "sufficiency IN ('insufficient', 'sufficient')",
            name="ck_identity_baselines_sufficiency",
        ),
        CheckConstraint(
            "data_class IN ('lab_live', 'synthetic_fixture', 'demo')",
            name="ck_identity_baselines_data_class",
        ),
        UniqueConstraint(
            "identity_id",
            "feature",
            "method_version",
            "baseline_start",
            "baseline_end",
            name="uq_identity_baselines_window",
        ),
        Index("ix_identity_baselines_identity_built", "identity_id", "built_at"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    identity_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("identities.id", ondelete="CASCADE"),
        nullable=False,
    )
    feature: Mapped[str] = mapped_column(String(64), nullable=False)
    method: Mapped[str] = mapped_column(String(64), nullable=False)
    method_version: Mapped[str] = mapped_column(String(40), nullable=False)
    baseline_start: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    baseline_end: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    sample_size: Mapped[int] = mapped_column(Integer, nullable=False)
    parameters: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False, default=dict)
    sufficiency: Mapped[str] = mapped_column(String(20), nullable=False)
    data_class: Mapped[str] = mapped_column(String(24), nullable=False)
    built_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )


class IdentityAnomaly(Base):
    __tablename__ = "identity_anomalies"
    __table_args__ = (
        CheckConstraint(
            "sufficiency IN ('insufficient', 'sufficient')",
            name="ck_identity_anomalies_sufficiency",
        ),
        CheckConstraint(
            "data_class IN ('lab_live', 'synthetic_fixture', 'demo')",
            name="ck_identity_anomalies_data_class",
        ),
        UniqueConstraint(
            "identity_id",
            "feature",
            "method_version",
            "analysis_start",
            "analysis_end",
            name="uq_identity_anomalies_window",
        ),
        Index("ix_identity_anomalies_identity_detected", "identity_id", "detected_at"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    identity_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("identities.id", ondelete="CASCADE"),
        nullable=False,
    )
    baseline_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("identity_baselines.id", ondelete="SET NULL"), nullable=True
    )
    feature: Mapped[str] = mapped_column(String(64), nullable=False)
    method: Mapped[str] = mapped_column(String(64), nullable=False)
    method_version: Mapped[str] = mapped_column(String(40), nullable=False)
    analysis_start: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    analysis_end: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    observed: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False, default=dict)
    comparison: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False, default=dict)
    reason: Mapped[str] = mapped_column(Text, nullable=False)
    sufficiency: Mapped[str] = mapped_column(String(20), nullable=False)
    evidence: Mapped[list[dict[str, Any]]] = mapped_column(JSONB, nullable=False, default=list)
    data_class: Mapped[str] = mapped_column(String(24), nullable=False)
    detected_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )


class ModelConfiguration(Base):
    __tablename__ = "model_configurations"
    __table_args__ = (
        CheckConstraint("provider IN ('ollama')", name="ck_model_configurations_provider"),
        Index(
            "uq_model_configurations_enabled",
            "enabled",
            unique=True,
            postgresql_where=text("enabled"),
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    provider: Mapped[str] = mapped_column(String(24), nullable=False, default="ollama")
    model_name: Mapped[str] = mapped_column(String(128), nullable=False)
    base_url: Mapped[str] = mapped_column(String(512), nullable=False)
    enabled: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    secret_ref: Mapped[str | None] = mapped_column(String(255), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now(), onupdate=func.now()
    )

    runs: Mapped[list[InvestigationRun]] = relationship(back_populates="model_configuration")


class InvestigationRun(Base):
    __tablename__ = "investigation_runs"
    __table_args__ = (
        CheckConstraint(
            "subject_type IN ('identity', 'asset')", name="ck_investigation_runs_subject_type"
        ),
        CheckConstraint(
            "status IN ('completed', 'invalid_output', 'unavailable')",
            name="ck_investigation_runs_status",
        ),
        Index("ix_investigation_runs_subject_created", "subject_type", "subject_id", "created_at"),
        Index("ix_investigation_runs_created_by_created", "created_by", "created_at"),
        Index("ix_investigation_runs_incident_created", "incident_id", "created_at"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    subject_type: Mapped[str] = mapped_column(String(16), nullable=False)
    subject_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), nullable=False)
    incident_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("incidents.id", ondelete="CASCADE"),
        nullable=True,
    )
    model_configuration_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("model_configurations.id", ondelete="SET NULL"),
        nullable=True,
    )
    status: Mapped[str] = mapped_column(String(20), nullable=False)
    request_sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    provider: Mapped[str] = mapped_column(String(24), nullable=False)
    model_name: Mapped[str] = mapped_column(String(128), nullable=False)
    context_schema_version: Mapped[str] = mapped_column(String(40), nullable=False)
    output_schema_version: Mapped[str] = mapped_column(String(40), nullable=False)
    response: Mapped[dict[str, Any] | None] = mapped_column(JSONB, nullable=True)
    error: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_by: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    model_configuration: Mapped[ModelConfiguration | None] = relationship(back_populates="runs")


class Incident(Base):
    __tablename__ = "incidents"
    __table_args__ = (
        CheckConstraint(
            "severity IN ('low', 'medium', 'high', 'critical')",
            name="ck_incidents_severity",
        ),
        CheckConstraint(
            "status IN ('new', 'investigating', 'contained_simulated', 'closed')",
            name="ck_incidents_status",
        ),
        Index("ix_incidents_status_created", "status", "created_at"),
        Index("ix_incidents_severity_created", "severity", "created_at"),
        Index("ix_incidents_assigned_created", "assigned_to", "created_at"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    severity: Mapped[str] = mapped_column(String(16), nullable=False)
    status: Mapped[str] = mapped_column(String(24), nullable=False, default="new")
    assigned_to: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    opened_by: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    closed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    closure_summary: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
        onupdate=func.now(),
    )


class IncidentEvent(Base):
    __tablename__ = "incident_events"
    __table_args__ = (
        CheckConstraint(
            "relation IN ('trigger', 'context', 'analyst_added')",
            name="ck_incident_events_relation",
        ),
        CheckConstraint(
            "(normalized_event_id IS NOT NULL AND alert_id IS NULL) OR "
            "(normalized_event_id IS NULL AND alert_id IS NOT NULL)",
            name="ck_incident_events_source",
        ),
        UniqueConstraint(
            "incident_id",
            "normalized_event_id",
            "relation",
            name="uq_incident_events_incident_event_relation",
        ),
        UniqueConstraint(
            "incident_id", "alert_id", "relation", name="uq_incident_events_incident_alert_relation"
        ),
        Index("ix_incident_events_incident_created", "incident_id", "created_at"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    incident_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("incidents.id", ondelete="CASCADE"), nullable=False
    )
    normalized_event_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("normalized_events.id", ondelete="CASCADE"), nullable=True
    )
    alert_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("alerts.id", ondelete="SET NULL"), nullable=True
    )
    relation: Mapped[str] = mapped_column(String(16), nullable=False)
    added_by: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )


class IncidentNote(Base):
    __tablename__ = "incident_notes"
    __table_args__ = (Index("ix_incident_notes_incident_created", "incident_id", "created_at"),)

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    incident_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("incidents.id", ondelete="CASCADE"), nullable=False
    )
    author_user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    body: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )


class Evidence(Base):
    __tablename__ = "evidence"
    __table_args__ = (
        CheckConstraint(
            "source_type IN ('event', 'upload', 'export')", name="ck_evidence_source_type"
        ),
        CheckConstraint("char_length(sha256) = 64", name="ck_evidence_sha256_length"),
        UniqueConstraint("incident_id", "normalized_event_id", name="uq_evidence_incident_event"),
        Index("ix_evidence_incident_collected", "incident_id", "collected_at"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    incident_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("incidents.id", ondelete="CASCADE"), nullable=False
    )
    normalized_event_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("normalized_events.id", ondelete="SET NULL"), nullable=True
    )
    sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    source_type: Mapped[str] = mapped_column(String(16), nullable=False)
    source_identifier: Mapped[str] = mapped_column(String(512), nullable=False)
    collected_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    collected_by: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    storage_ref: Mapped[str] = mapped_column(String(512), nullable=False)
    data_class: Mapped[str] = mapped_column(String(24), nullable=False)
    mime_type: Mapped[str | None] = mapped_column(String(128), nullable=True)
    byte_size: Mapped[int] = mapped_column(Integer, nullable=False)
    original_filename: Mapped[str | None] = mapped_column(String(255), nullable=True)


class EvidenceCustody(Base):
    __tablename__ = "evidence_custody"
    __table_args__ = (
        CheckConstraint(
            "action IN ('collected', 'transferred', 'verified', 'exported')",
            name="ck_evidence_custody_action",
        ),
        Index("ix_evidence_custody_evidence_at", "evidence_id", "at"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    evidence_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("evidence.id", ondelete="CASCADE"), nullable=False
    )
    action: Mapped[str] = mapped_column(String(16), nullable=False)
    actor_user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    custodied_at: Mapped[datetime] = mapped_column(
        "at", DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    detail: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False, default=dict)
    sha256: Mapped[str | None] = mapped_column(String(64), nullable=True)
    matched: Mapped[bool | None] = mapped_column(Boolean, nullable=True)


class Playbook(Base):
    __tablename__ = "playbooks"
    __table_args__ = (
        CheckConstraint("mode IN ('simulation', 'live')", name="ck_playbooks_mode"),
        CheckConstraint(
            "action_type IN ('disable_account', 'lock_account', 'block_ip', 'revoke_sessions')",
            name="ck_playbooks_action_type",
        ),
        UniqueConstraint("key", name="uq_playbooks_key"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    key: Mapped[str] = mapped_column(String(128), nullable=False)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    mode: Mapped[str] = mapped_column(String(16), nullable=False)
    action_type: Mapped[str] = mapped_column(String(32), nullable=False)
    enabled: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
        onupdate=func.now(),
    )


class ResponseApproval(Base):
    __tablename__ = "response_approvals"
    __table_args__ = (
        CheckConstraint(
            "target_type IN ('identity', 'asset', 'ip_address', 'session')",
            name="ck_response_approvals_target_type",
        ),
        CheckConstraint(
            "status IN ('pending', 'approved', 'rejected', 'expired', 'consumed')",
            name="ck_response_approvals_status",
        ),
        CheckConstraint(
            "approved_by IS NULL OR requested_by IS NULL OR approved_by <> requested_by",
            name="ck_response_approvals_second_person",
        ),
        Index("ix_response_approvals_incident_created", "incident_id", "created_at"),
        Index("ix_response_approvals_status_expires", "status", "expires_at"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    playbook_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("playbooks.id", ondelete="RESTRICT"), nullable=False
    )
    incident_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("incidents.id", ondelete="CASCADE"), nullable=False
    )
    requested_by: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    approved_by: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    target_type: Mapped[str] = mapped_column(String(16), nullable=False)
    target_identifier: Mapped[str] = mapped_column(String(255), nullable=False)
    environment_name: Mapped[str] = mapped_column(String(128), nullable=False)
    status: Mapped[str] = mapped_column(String(16), nullable=False, default="pending")
    reason: Mapped[str] = mapped_column(Text, nullable=False)
    decided_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    consumed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )


class ResponseExecution(Base):
    __tablename__ = "response_executions"
    __table_args__ = (
        CheckConstraint("mode IN ('simulation', 'live')", name="ck_response_executions_mode"),
        CheckConstraint(
            "status IN ('queued', 'succeeded', 'failed', 'rolled_back')",
            name="ck_response_executions_status",
        ),
        CheckConstraint(
            "mode = 'simulation' OR lab_authorization_id IS NOT NULL",
            name="ck_response_executions_lab_authorization",
        ),
        UniqueConstraint("approval_id", name="uq_response_executions_approval"),
        Index("ix_response_executions_incident_created", "incident_id", "created_at"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    approval_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("response_approvals.id", ondelete="RESTRICT"),
        nullable=False,
    )
    incident_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("incidents.id", ondelete="CASCADE"), nullable=False
    )
    playbook_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("playbooks.id", ondelete="RESTRICT"), nullable=False
    )
    mode: Mapped[str] = mapped_column(String(16), nullable=False)
    status: Mapped[str] = mapped_column(String(16), nullable=False)
    started_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    result: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False, default=dict)
    rollback_detail: Mapped[dict[str, Any] | None] = mapped_column(JSONB, nullable=True)
    actor_user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    lab_authorization_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("lab_authorizations.id", ondelete="SET NULL"), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )


class ThreatIndicator(Base):
    __tablename__ = "threat_indicators"
    __table_args__ = (
        CheckConstraint(
            "indicator_type IN ('ip', 'domain', 'sha256')",
            name="ck_threat_indicators_type",
        ),
        CheckConstraint(
            "data_class IN ('lab_live', 'synthetic_fixture', 'demo')",
            name="ck_threat_indicators_data_class",
        ),
        UniqueConstraint("indicator_type", "value", name="uq_threat_indicators_type_value"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    indicator_type: Mapped[str] = mapped_column(String(16), nullable=False)
    value: Mapped[str] = mapped_column(String(255), nullable=False)
    first_seen_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    data_class: Mapped[str] = mapped_column(String(20), nullable=False)


class ThreatEnrichment(Base):
    __tablename__ = "threat_enrichments"
    __table_args__ = (
        CheckConstraint(
            "provider IN ('fixture', 'http')",
            name="ck_threat_enrichments_provider",
        ),
        CheckConstraint(
            "status IN ('active', 'invalid_output', 'unavailable')",
            name="ck_threat_enrichments_status",
        ),
        UniqueConstraint(
            "indicator_id",
            "provider",
            "provider_ref",
            "fetched_at",
            name="uq_threat_enrichments_indicator_provider_fetched",
        ),
        Index("ix_threat_enrichments_indicator_fetched", "indicator_id", "fetched_at"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    indicator_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("threat_indicators.id", ondelete="CASCADE"),
        nullable=False,
    )
    provider: Mapped[str] = mapped_column(String(40), nullable=False)
    provider_ref: Mapped[str | None] = mapped_column(String(255), nullable=True)
    fetched_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    confidence: Mapped[float | None] = mapped_column(Float, nullable=True)
    attribution: Mapped[str | None] = mapped_column(String(255), nullable=True)
    status: Mapped[str] = mapped_column(String(24), nullable=False, default="active")
    raw: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False, default=dict)


class DetectionFeedbackReview(Base):
    __tablename__ = "detection_feedback_reviews"
    __table_args__ = (
        CheckConstraint(
            "status IN ('open', 'reviewed', 'rule_change_proposed', 'closed_no_change')",
            name="ck_detection_feedback_reviews_status",
        ),
        UniqueConstraint("feedback_id", name="uq_detection_feedback_reviews_feedback"),
        Index("ix_detection_feedback_reviews_status_created", "status", "created_at"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    feedback_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("alert_feedback.id", ondelete="CASCADE"),
        nullable=False,
    )
    rule_key: Mapped[str] = mapped_column(String(80), nullable=False)
    rule_version: Mapped[str | None] = mapped_column(String(32), nullable=True)
    status: Mapped[str] = mapped_column(String(24), nullable=False, default="open")
    reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    reviewed_by: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )


class InvestigationQualityReview(Base):
    __tablename__ = "investigation_quality_reviews"
    __table_args__ = (
        CheckConstraint(
            "status IN ('passed', 'needs_review', 'invalid_output', 'unavailable')",
            name="ck_investigation_quality_reviews_status",
        ),
        UniqueConstraint("run_id", "method_version", name="uq_investigation_quality_run_method"),
        Index("ix_investigation_quality_reviews_run_created", "run_id", "created_at"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    run_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("investigation_runs.id", ondelete="CASCADE"),
        nullable=False,
    )
    method_version: Mapped[str] = mapped_column(String(40), nullable=False)
    status: Mapped[str] = mapped_column(String(24), nullable=False)
    result: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False)
    recommendations: Mapped[list[str]] = mapped_column(JSONB, nullable=False, default=list)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )


class MfaCredential(Base):
    __tablename__ = "mfa_credentials"
    __table_args__ = (
        CheckConstraint("method = 'totp'", name="ck_mfa_credentials_method"),
        CheckConstraint(
            "status IN ('pending', 'active', 'disabled')",
            name="ck_mfa_credentials_status",
        ),
        UniqueConstraint("user_id", name="uq_mfa_credentials_user_id"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
    )
    method: Mapped[str] = mapped_column(String(16), nullable=False, default="totp")
    status: Mapped[str] = mapped_column(String(16), nullable=False, default="pending")
    encrypted_secret: Mapped[str] = mapped_column(String(255), nullable=False)
    secret_ref: Mapped[str] = mapped_column(String(128), nullable=False)
    credential_metadata: Mapped[dict[str, Any]] = mapped_column(
        "metadata", JSONB, nullable=False, default=dict
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
        onupdate=func.now(),
    )
    last_used_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class MfaRecoveryCode(Base):
    __tablename__ = "mfa_recovery_codes"
    __table_args__ = (
        Index("ix_mfa_recovery_codes_user_id", "user_id"),
        UniqueConstraint("code_hash", name="uq_mfa_recovery_codes_code_hash"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
    )
    code_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    used_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
