from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

IncidentSeverity = Literal["low", "medium", "high", "critical"]
IncidentStatus = Literal["new", "investigating", "contained_simulated", "closed"]
IncidentEventRelation = Literal["trigger", "context", "analyst_added"]


class IncidentCreateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    title: str = Field(min_length=1, max_length=200)
    severity: IncidentSeverity
    alert_id: uuid.UUID | None = None
    normalized_event_id: uuid.UUID | None = None

    @model_validator(mode="after")
    def validate_source(self) -> IncidentCreateRequest:
        if self.alert_id is None and self.normalized_event_id is None:
            raise ValueError("an alert_id or normalized_event_id is required")
        return self


class IncidentView(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    title: str
    severity: IncidentSeverity
    status: IncidentStatus
    assigned_to: uuid.UUID | None = None
    opened_by: uuid.UUID | None = None
    closed_at: datetime | None = None
    closure_summary: str | None = None
    created_at: datetime
    updated_at: datetime
    alert_ids: list[uuid.UUID] = Field(default_factory=list[uuid.UUID])
    normalized_event_ids: list[uuid.UUID] = Field(default_factory=list[uuid.UUID])
    evidence_count: int = 0


class IncidentListResponse(BaseModel):
    items: list[IncidentView]
    next_cursor: str | None = None
    limitations: list[str] = Field(default_factory=list)


class IncidentNoteCreateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    body: str = Field(min_length=1, max_length=10_000)


class IncidentNoteView(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    incident_id: uuid.UUID
    author_user_id: uuid.UUID | None = None
    body: str
    created_at: datetime


class IncidentEventCreateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    relation: IncidentEventRelation
    alert_id: uuid.UUID | None = None
    normalized_event_id: uuid.UUID | None = None

    @model_validator(mode="after")
    def validate_source(self) -> IncidentEventCreateRequest:
        if (self.alert_id is None) == (self.normalized_event_id is None):
            raise ValueError("exactly one of alert_id or normalized_event_id is required")
        return self


class IncidentEventView(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    incident_id: uuid.UUID
    alert_id: uuid.UUID | None = None
    normalized_event_id: uuid.UUID | None = None
    relation: IncidentEventRelation
    added_by: uuid.UUID | None = None
    created_at: datetime


class IncidentTransitionRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    status: IncidentStatus
    summary: str | None = Field(default=None, max_length=2_000)


class IncidentTimelineItem(BaseModel):
    id: uuid.UUID
    kind: Literal["incident", "event", "note", "evidence", "transition", "response"]
    at: datetime
    summary: str
    details: dict[str, Any] = Field(default_factory=dict)


class IncidentTimelineResponse(BaseModel):
    incident_id: uuid.UUID
    items: list[IncidentTimelineItem]
    limitations: list[str] = Field(default_factory=list)


class IncidentReportView(BaseModel):
    incident: IncidentView
    timeline: IncidentTimelineResponse
    evidence_ids: list[uuid.UUID] = Field(default_factory=list[uuid.UUID])
    limitations: list[str] = Field(default_factory=list)


class InvestigationCreateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    subject_type: Literal["identity", "asset"]
    subject_id: uuid.UUID
    focus: str | None = Field(default=None, max_length=500)
