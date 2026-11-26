from __future__ import annotations

import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.schemas.ingestion import DataClass

EvidenceSourceType = Literal["event", "upload", "export"]
EvidenceCustodyAction = Literal["collected", "transferred", "verified", "exported"]


class EvidenceUploadRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    content_base64: str = Field(min_length=4)
    filename: str = Field(min_length=1, max_length=255)
    mime_type: str = Field(min_length=1, max_length=128)
    data_class: DataClass
    note: str | None = Field(default=None, max_length=1_000)

    @model_validator(mode="after")
    def validate_filename(self) -> EvidenceUploadRequest:
        if "/" in self.filename or "\\" in self.filename:
            raise ValueError("filename must not contain path separators")
        if self.filename in {".", ".."}:
            raise ValueError("filename is not valid")
        return self


class EvidenceView(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    incident_id: uuid.UUID
    normalized_event_id: uuid.UUID | None = None
    sha256: str
    source_type: EvidenceSourceType
    source_identifier: str
    collected_at: datetime
    collected_by: uuid.UUID | None = None
    mime_type: str | None = None
    byte_size: int
    original_filename: str | None = None
    data_class: DataClass


class EvidenceListResponse(BaseModel):
    items: list[EvidenceView]
    limitations: list[str] = Field(default_factory=list)


class EvidenceCustodyView(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    evidence_id: uuid.UUID
    action: EvidenceCustodyAction
    actor_user_id: uuid.UUID | None = None
    at: datetime
    sha256: str | None = None
    matched: bool | None = None
    detail: dict[str, object] = Field(default_factory=dict)


class EvidenceCustodyResponse(BaseModel):
    evidence_id: uuid.UUID
    items: list[EvidenceCustodyView]


class EvidenceVerifyView(BaseModel):
    evidence_id: uuid.UUID
    expected_sha256: str
    actual_sha256: str
    matched: bool
    verified_at: datetime
    limitations: list[str] = Field(default_factory=list)


class EvidenceDownloadView(BaseModel):
    evidence_id: uuid.UUID
    filename: str
    mime_type: str
    content_base64: str
    sha256: str
    limitations: list[str] = Field(default_factory=list)
