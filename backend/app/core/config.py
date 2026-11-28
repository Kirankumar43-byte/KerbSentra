from __future__ import annotations

import ipaddress
from functools import lru_cache
from pathlib import Path
from typing import Literal
from urllib.parse import quote_plus, urlparse

from pydantic import Field, SecretStr, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parents[2]


def validate_private_base_url(value: str, field_name: str) -> str:
    cleaned = value.strip().rstrip("/")
    if not cleaned:
        raise ValueError(f"{field_name} must not be empty")
    parsed = urlparse(cleaned)
    if parsed.scheme not in {"http", "https"}:
        raise ValueError(f"{field_name} must use http or https")
    if parsed.username or parsed.password or parsed.query or parsed.fragment:
        raise ValueError(f"{field_name} must not contain credentials, query, or fragment")
    host = parsed.hostname
    if not host:
        raise ValueError(f"{field_name} must contain a hostname")
    if host.casefold() != "localhost":
        try:
            address = ipaddress.ip_address(host)
        except ValueError as exc:
            raise ValueError(f"{field_name} must be a loopback or private IP literal") from exc
        if not (address.is_loopback or address.is_private):
            raise ValueError(f"{field_name} must be a loopback or private IP literal")
    if parsed.port is not None and not 1 <= parsed.port <= 65535:
        raise ValueError(f"{field_name} has an invalid port")
    return cleaned


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=(str(BACKEND_DIR / ".env"), ".env"),
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    app_env: Literal["local", "test", "staging", "production"] = "local"
    app_name: str = "KERBSENTRA"
    api_title: str = "KERBSENTRA API"
    api_version: str = "0.5.0"
    api_host: str = "127.0.0.1"
    api_port: int = Field(default=8000, ge=1, le=65535)
    api_docs_enabled: bool = True
    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"] = "INFO"

    cors_origins: str = "http://localhost:5173"
    trusted_hosts: str = ""
    security_headers_enabled: bool = True
    trust_proxy_headers: bool = False

    database_url: str = ""
    postgres_host: str = "127.0.0.1"
    postgres_port: int = Field(default=5432, ge=1, le=65535)
    postgres_db: str = "kerbsentra"
    postgres_user: str = ""
    postgres_password: SecretStr = SecretStr("")
    db_pool_size: int = Field(default=5, ge=1, le=50)
    db_max_overflow: int = Field(default=10, ge=0, le=100)
    db_pool_pre_ping: bool = True

    redis_enabled: bool = False
    redis_host: str = "127.0.0.1"
    redis_port: int = Field(default=6379, ge=1, le=65535)
    redis_db: int = Field(default=0, ge=0, le=15)
    redis_password: SecretStr = SecretStr("")
    redis_url_override: str = ""
    rate_limit_backend: Literal["memory", "redis"] = "memory"

    jwt_signing_key: SecretStr = SecretStr("")
    jwt_algorithm: Literal["HS256"] = "HS256"
    jwt_issuer: str = "kerbsentra"
    jwt_audience: str = "kerbsentra-api"
    access_token_ttl_seconds: int = Field(default=900, ge=60, le=86400)
    refresh_token_ttl_seconds: int = Field(default=604800, ge=300, le=2592000)

    auth_cookie_name: str = "kerbsentra_refresh"
    auth_cookie_secure: bool = False
    auth_cookie_samesite: Literal["strict", "lax"] = "strict"
    csrf_header_name: str = "X-CSRF-Token"

    login_rate_limit_attempts: int = Field(default=10, ge=1, le=1000)
    login_rate_limit_window_seconds: int = Field(default=900, ge=1, le=86400)
    mfa_challenge_ttl_seconds: int = Field(default=300, ge=30, le=900)
    mfa_totp_period_seconds: int = Field(default=30, ge=30, le=60)
    mfa_totp_skew_steps: int = Field(default=1, ge=0, le=2)
    mfa_recovery_code_count: int = Field(default=8, ge=4, le=16)
    mfa_rate_limit_attempts: int = Field(default=5, ge=1, le=100)
    mfa_rate_limit_window_seconds: int = Field(default=900, ge=1, le=86400)
    password_min_length: int = Field(default=12, ge=8, le=128)
    password_max_length: int = Field(default=1024, ge=64, le=4096)
    session_user_agent_max_length: int = Field(default=512, ge=64, le=2048)

    ingestion_shared_secret: SecretStr = SecretStr("")
    ingestion_rate_limit_attempts: int = Field(default=600, ge=1, le=10000)
    ingestion_rate_limit_window_seconds: int = Field(default=60, ge=1, le=86400)
    ingestion_max_body_bytes: int = Field(default=2_000_000, ge=1024, le=20_000_000)
    ingestion_max_batch_events: int = Field(default=500, ge=1, le=5000)
    ingestion_max_event_bytes: int = Field(default=100_000, ge=256, le=1_000_000)
    ingestion_max_clock_skew_seconds: int = Field(default=86_400, ge=60, le=604_800)

    detection_max_replay_events: int = Field(default=5_000, ge=100, le=50_000)
    detection_max_replay_rules: int = Field(default=50, ge=1, le=200)
    detection_max_replay_hours: int = Field(default=168, ge=1, le=720)
    detection_max_definition_bytes: int = Field(default=65_536, ge=1_024, le=1_000_000)
    detection_rate_limit_attempts: int = Field(default=120, ge=1, le=10_000)
    detection_rate_limit_window_seconds: int = Field(default=60, ge=1, le=86_400)

    lab_authorization_required: bool = True
    telemetry_stale_after_seconds: int = Field(default=3_600, ge=60, le=604_800)

    risk_auth_failure_weight: int = Field(default=12, ge=0, le=40)
    risk_success_after_failures_weight: int = Field(default=10, ge=0, le=40)
    risk_multiple_alerts_weight: int = Field(default=14, ge=0, le=40)
    risk_high_severity_alert_weight: int = Field(default=18, ge=0, le=40)
    risk_privileged_identity_weight: int = Field(default=8, ge=0, le=40)
    risk_privilege_change_weight: int = Field(default=16, ge=0, le=40)
    risk_account_creation_weight: int = Field(default=10, ge=0, le=40)
    risk_multi_endpoint_weight: int = Field(default=10, ge=0, le=40)
    risk_suspicious_powershell_weight: int = Field(default=12, ge=0, le=40)
    risk_kerberos_weight: int = Field(default=12, ge=0, le=40)
    risk_correlated_evidence_weight: int = Field(default=10, ge=0, le=40)
    risk_dormant_activity_weight: int = Field(default=8, ge=0, le=40)
    risk_guarded_threshold: int = Field(default=20, ge=1, le=100)
    risk_elevated_threshold: int = Field(default=40, ge=1, le=100)
    risk_high_threshold: int = Field(default=60, ge=1, le=100)
    risk_critical_threshold: int = Field(default=80, ge=1, le=100)
    risk_window_hours: int = Field(default=72, ge=1, le=720)
    risk_recent_alert_hours: int = Field(default=168, ge=1, le=720)
    risk_min_auth_failures: int = Field(default=3, ge=1, le=50)
    risk_dormant_days: int = Field(default=90, ge=1, le=3650)
    risk_privileged_tiers: str = "domain_admin,enterprise_admin,privileged_user"
    analytics_max_events: int = Field(default=5_000, ge=100, le=50_000)
    analytics_max_alerts: int = Field(default=500, ge=50, le=5_000)
    analytics_lookback_hours: int = Field(default=720, ge=1, le=4_320)
    correlation_window_minutes: int = Field(default=60, ge=5, le=1_440)
    correlation_auth_failure_window_minutes: int = Field(default=30, ge=5, le=1_440)
    baseline_period_days: int = Field(default=14, ge=3, le=90)
    baseline_analysis_days: int = Field(default=1, ge=1, le=30)
    baseline_min_samples: int = Field(default=5, ge=2, le=365)
    baseline_deviation_multiplier: float = Field(default=2.0, ge=1.1, le=5.0)

    ai_enabled: bool = False
    ollama_base_url: str = "http://127.0.0.1:11434"
    ollama_model: str = "qwen2.5:7b-instruct"
    ollama_timeout_seconds: int = Field(default=30, ge=1, le=300)
    ai_max_context_chars: int = Field(default=12_000, ge=1_000, le=100_000)
    ai_max_evidence_items: int = Field(default=50, ge=5, le=500)
    ai_max_response_bytes: int = Field(default=65_536, ge=1_024, le=1_000_000)
    ai_rate_limit_attempts: int = Field(default=10, ge=1, le=1_000)
    ai_rate_limit_window_seconds: int = Field(default=3_600, ge=60, le=86_400)
    ai_context_schema_version: str = "phase8-context-v1"
    ai_output_schema_version: str = "phase8-output-v1"

    threat_intel_provider: Literal["", "fixture", "http"] = ""
    threat_intel_base_url: str = ""
    threat_intel_api_key: SecretStr = SecretStr("")
    threat_intel_secret_ref: str = ""
    threat_intel_timeout_seconds: int = Field(default=5, ge=1, le=60)
    threat_intel_max_response_bytes: int = Field(default=65_536, ge=1_024, le=1_000_000)
    threat_intel_rate_limit_attempts: int = Field(default=30, ge=1, le=1_000)
    threat_intel_rate_limit_window_seconds: int = Field(default=3_600, ge=60, le=86_400)
    threat_intel_max_indicators: int = Field(default=20, ge=1, le=100)
    threat_intel_cache_ttl_seconds: int = Field(default=3_600, ge=60, le=604_800)

    response_mode: Literal["simulation"] = "simulation"
    response_environment_allowlist: str = "local-simulation"
    response_approval_ttl_seconds: int = Field(default=900, ge=60, le=86_400)

    evidence_storage_dir: str = "var/evidence"
    evidence_max_upload_bytes: int = Field(default=10_485_760, ge=1_024, le=52_428_800)
    evidence_allowed_extensions: str = ".txt,.log,.json,.ndjson,.csv,.pdf,.png,.jpg,.jpeg"
    evidence_allowed_mime_types: str = (
        "text/plain,application/json,application/x-ndjson,text/csv,"
        "application/pdf,image/png,image/jpeg"
    )

    wazuh_integration_mode: Literal["fixture", "live", "disabled"] = "fixture"
    wazuh_api_base_url: str = ""
    wazuh_api_username: str = ""
    wazuh_api_password: SecretStr = SecretStr("")
    wazuh_api_secret_ref: str = ""
    wazuh_api_version: str = "4.7.0"
    wazuh_verify_tls: bool = True
    wazuh_timeout_seconds: int = Field(default=10, ge=1, le=120)
    wazuh_max_events_per_poll: int = Field(default=500, ge=1, le=5_000)
    wazuh_max_pages: int = Field(default=10, ge=1, le=100)

    directory_integration_mode: Literal["fixture", "live", "disabled"] = "fixture"
    directory_host: str = ""
    directory_base_dn: str = ""
    directory_bind_dn: str = ""
    directory_password: SecretStr = SecretStr("")
    directory_secret_ref: str = ""
    directory_read_only: bool = True
    directory_timeout_seconds: int = Field(default=10, ge=1, le=120)
    directory_max_entries: int = Field(default=5_000, ge=1, le=50_000)

    @field_validator("app_name", "api_title")
    @classmethod
    def strip_display_names(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("display name must not be empty")
        return cleaned

    @field_validator("jwt_signing_key")
    @classmethod
    def validate_signing_key(cls, value: SecretStr) -> SecretStr:
        raw = value.get_secret_value()
        if len(raw) < 32:
            raise ValueError("JWT_SIGNING_KEY must contain at least 32 characters")
        return value

    @field_validator("csrf_header_name")
    @classmethod
    def validate_header_name(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned or any(ch.isspace() for ch in cleaned):
            raise ValueError("CSRF header name must be a valid HTTP header name")
        return cleaned

    @field_validator("ollama_base_url")
    @classmethod
    def validate_ollama_url(cls, value: str) -> str:
        return validate_private_base_url(value, "OLLAMA_BASE_URL")

    @field_validator("threat_intel_base_url")
    @classmethod
    def validate_threat_intel_url(cls, value: str) -> str:
        cleaned = value.strip().rstrip("/")
        if not cleaned:
            return ""
        parsed = urlparse(cleaned)
        if parsed.scheme not in {"http", "https"}:
            raise ValueError("THREAT_INTEL_BASE_URL must use http or https")
        if parsed.username or parsed.password or parsed.query or parsed.fragment:
            raise ValueError(
                "THREAT_INTEL_BASE_URL must not contain credentials, query, or fragment"
            )
        if not parsed.hostname:
            raise ValueError("THREAT_INTEL_BASE_URL must contain a hostname")
        if parsed.port is not None and not 1 <= parsed.port <= 65_535:
            raise ValueError("THREAT_INTEL_BASE_URL has an invalid port")
        return cleaned

    @field_validator("ollama_model", "ai_context_schema_version", "ai_output_schema_version")
    @classmethod
    def validate_ai_identifiers(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned or any(ch.isspace() for ch in cleaned):
            raise ValueError("AI model and schema identifiers must not contain whitespace")
        return cleaned

    @model_validator(mode="after")
    def validate_environment(self) -> Settings:
        if not self.database_url and not self.postgres_user:
            raise ValueError("POSTGRES_USER or DATABASE_URL is required")
        if self.rate_limit_backend == "redis" and not self.redis_enabled:
            raise ValueError("RATE_LIMIT_BACKEND=redis requires REDIS_ENABLED=true")
        thresholds = (
            self.risk_guarded_threshold,
            self.risk_elevated_threshold,
            self.risk_high_threshold,
            self.risk_critical_threshold,
        )
        if thresholds != tuple(sorted(thresholds)) or len(set(thresholds)) != len(thresholds):
            raise ValueError("risk thresholds must be strictly increasing")
        if not self.risk_privileged_tiers.strip():
            raise ValueError("RISK_PRIVILEGED_TIERS must not be empty")
        if self.threat_intel_provider == "http" and not self.threat_intel_base_url:
            raise ValueError("THREAT_INTEL_BASE_URL is required for the http provider")
        if self.app_env == "production" and self.threat_intel_base_url.startswith("http://"):
            raise ValueError("THREAT_INTEL_BASE_URL must use HTTPS in production")
        if not self.response_environment_allowlist.strip():
            raise ValueError("RESPONSE_ENVIRONMENT_ALLOWLIST must not be empty")
        if not self.evidence_allowed_extensions.strip():
            raise ValueError("EVIDENCE_ALLOWED_EXTENSIONS must not be empty")
        if not self.evidence_allowed_mime_types.strip():
            raise ValueError("EVIDENCE_ALLOWED_MIME_TYPES must not be empty")
        if self.app_env == "production":
            if self.rate_limit_backend != "redis":
                raise ValueError("RATE_LIMIT_BACKEND=redis is required in production")
            if not self.auth_cookie_secure:
                raise ValueError("AUTH_COOKIE_SECURE must be true in production")
            if "*" in self.cors_origin_list:
                raise ValueError("wildcard CORS origins are not allowed in production")
            if not self.ingestion_shared_secret.get_secret_value():
                raise ValueError("INGESTION_SHARED_SECRET is required in production")
            if self.wazuh_integration_mode == "fixture":
                raise ValueError("WAZUH_INTEGRATION_MODE=fixture is not allowed in production")
            if self.directory_integration_mode == "fixture":
                raise ValueError("DIRECTORY_INTEGRATION_MODE=fixture is not allowed in production")
            if self.wazuh_integration_mode == "live" and not self.wazuh_api_base_url.startswith(
                "https://"
            ):
                raise ValueError("WAZUH_API_BASE_URL must use HTTPS in production")
        if not self.directory_read_only:
            raise ValueError("DIRECTORY_READ_ONLY must remain true")
        if self.wazuh_integration_mode == "live":
            if not self.wazuh_api_base_url:
                raise ValueError("WAZUH_API_BASE_URL is required in live mode")
            if not self.wazuh_api_secret_ref and (
                not self.wazuh_api_username or not self.wazuh_api_password.get_secret_value()
            ):
                raise ValueError(
                    "WAZUH_API_SECRET_REF or WAZUH_API_USERNAME/PASSWORD is required in live mode"
                )
        if self.directory_integration_mode == "live":
            if not self.directory_host or not self.directory_base_dn or not self.directory_bind_dn:
                raise ValueError(
                    "DIRECTORY_HOST, DIRECTORY_BASE_DN, and DIRECTORY_BIND_DN "
                    "are required in live mode"
                )
            if not self.directory_secret_ref and not self.directory_password.get_secret_value():
                raise ValueError(
                    "DIRECTORY_SECRET_REF or DIRECTORY_PASSWORD is required in live mode"
                )
        return self

    @property
    def sqlalchemy_database_url(self) -> str:
        if self.database_url:
            return self.database_url
        user = quote_plus(self.postgres_user)
        password = quote_plus(self.postgres_password.get_secret_value())
        credentials = user if not password else f"{user}:{password}"
        return (
            f"postgresql+asyncpg://{credentials}@"
            f"{self.postgres_host}:{self.postgres_port}/{self.postgres_db}"
        )

    @property
    def redis_url(self) -> str:
        if self.redis_url_override:
            return self.redis_url_override
        password = quote_plus(self.redis_password.get_secret_value())
        credentials = "" if not password else f":{password}@"
        return f"redis://{credentials}{self.redis_host}:{self.redis_port}/{self.redis_db}"

    @property
    def cors_origin_list(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]

    @property
    def trusted_host_list(self) -> list[str]:
        return [host.strip() for host in self.trusted_hosts.split(",") if host.strip()]

    @property
    def response_environment_list(self) -> list[str]:
        return [
            value.strip()
            for value in self.response_environment_allowlist.split(",")
            if value.strip()
        ]

    @property
    def evidence_storage_path(self) -> Path:
        configured = Path(self.evidence_storage_dir)
        if configured.is_absolute():
            return configured
        return BACKEND_DIR / configured

    @property
    def evidence_allowed_extension_list(self) -> list[str]:
        return [
            value.strip().lower()
            for value in self.evidence_allowed_extensions.split(",")
            if value.strip()
        ]

    @property
    def evidence_allowed_mime_type_list(self) -> list[str]:
        return [
            value.strip().lower()
            for value in self.evidence_allowed_mime_types.split(",")
            if value.strip()
        ]

    @property
    def is_test(self) -> bool:
        return self.app_env == "test"


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()
