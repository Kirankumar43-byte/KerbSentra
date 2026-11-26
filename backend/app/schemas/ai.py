from __future__ import annotations

import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.ai.schemas import InvestigationOutput
from app.core.config import validate_private_base_url

AISubjectType = Literal["identity", "asset"]
AIRunStatus = Literal["completed", "invalid_output", "unavailable"]
AIProviderName = Literal["ollama"]


class InvestigationCreateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    subject_type: AISubjectType
    subject_id: uuid.UUID
    incident_id: uuid.UUID | None = None
    focus: str | None = Field(default=None, max_length=500)


class InvestigationRunView(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    subject_type: AISubjectType
    subject_id: uuid.UUID
    incident_id: uuid.UUID | None = None
    status: AIRunStatus
    provider: AIProviderName
    model_name: str
    request_sha256: str
    response: InvestigationOutput | None = None
    error: str | None = None
    created_by: uuid.UUID | None = None
    created_at: datetime
    finished_at: datetime | None = None
    model_generated: bool = True
    limitations: list[str] = Field(default_factory=list[str])


class InvestigationRunListResponse(BaseModel):
    items: list[InvestigationRunView]
    next_cursor: str | None = None
    limitations: list[str] = Field(default_factory=list[str])


class ModelConfigurationView(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    provider: AIProviderName
    model_name: str
    base_url: str
    enabled: bool
    secret_configured: bool
    created_at: datetime
    updated_at: datetime


class ModelConfigurationListResponse(BaseModel):
    items: list[ModelConfigurationView]
    limitations: list[str] = Field(default_factory=list[str])


class ModelConfigurationUpdateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    model_name: str | None = Field(default=None, min_length=1, max_length=128)
    base_url: str | None = None
    enabled: bool | None = None
    secret_ref: str | None = Field(default=None, max_length=255)

    @model_validator(mode="after")
    def validate_changes(self) -> ModelConfigurationUpdateRequest:
        if (
            self.model_name is None
            and self.base_url is None
            and self.enabled is None
            and self.secret_ref is None
        ):
            raise ValueError("at least one model configuration field is required")
        return self

    @model_validator(mode="after")
    def validate_base_url(self) -> ModelConfigurationUpdateRequest:
        if self.base_url is not None:
            self.base_url = validate_private_base_url(self.base_url, "base_url")
        if self.model_name is not None and any(ch.isspace() for ch in self.model_name.strip()):
            raise ValueError("model_name must not contain whitespace")
        return self
