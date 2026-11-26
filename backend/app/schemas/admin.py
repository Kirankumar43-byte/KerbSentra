from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, EmailStr, Field, SecretStr, model_validator


class UserCreateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    email: EmailStr
    display_name: str = Field(min_length=1, max_length=128)
    password: SecretStr = Field(min_length=12, max_length=1024)
    roles: list[str] = Field(min_length=1)


class UserUpdateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    display_name: str | None = Field(default=None, min_length=1, max_length=128)
    disabled: bool | None = None
    roles: list[str] | None = None

    @model_validator(mode="after")
    def ensure_change_requested(self) -> UserUpdateRequest:
        if self.display_name is None and self.disabled is None and self.roles is None:
            raise ValueError("at least one field must be supplied")
        return self


class UserAdminView(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    email: str
    display_name: str
    mfa_enabled: bool
    mfa_required: bool
    mfa_disabled_at: datetime | None
    disabled_at: datetime | None
    created_at: datetime
    updated_at: datetime
    roles: list[str]


class SessionView(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    user_id: uuid.UUID
    family_id: uuid.UUID
    ip_address: str | None
    user_agent: str | None
    created_at: datetime
    expires_at: datetime
    revoked_at: datetime | None
    reuse_detected_at: datetime | None
    last_used_at: datetime | None


class AuditLogView(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    actor_user_id: uuid.UUID | None
    actor_type: str
    action: str
    target_type: str | None
    target_id: uuid.UUID | None
    source_ip: str | None
    request_id: str | None
    context: dict[str, Any]
    created_at: datetime
