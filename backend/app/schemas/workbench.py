from __future__ import annotations

import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

FeedbackReviewStatus = Literal["open", "reviewed", "rule_change_proposed", "closed_no_change"]
FeedbackReviewDecision = Literal["reviewed", "rule_change_proposed", "closed_no_change"]


class TelemetryContextView(BaseModel):
    source_id: uuid.UUID | None = None
    source_name: str | None = None
    source_type: str
    status: str
    gap_type: str
    affected_rules: list[str] = Field(default_factory=list[str])
    observed_at: datetime | None = None


class FeedbackReviewView(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    feedback_id: uuid.UUID
    alert_id: uuid.UUID
    feedback_label: str
    feedback_reason: str | None = None
    rule_key: str
    rule_version: str | None = None
    version_id: uuid.UUID | None = None
    status: FeedbackReviewStatus
    reason: str | None = None
    reviewed_by: uuid.UUID | None = None
    created_at: datetime
    updated_at: datetime


class FeedbackReviewCreateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    decision: FeedbackReviewDecision
    reason: str | None = Field(default=None, max_length=2000)


class DetectionWorkbenchResponse(BaseModel):
    coverage_categories: dict[str, int]
    coverage_rules: list[dict[str, object]]
    telemetry_gaps: list[TelemetryContextView]
    feedback_reviews: list[FeedbackReviewView]
    limitations: list[str] = Field(default_factory=list[str])


class FeedbackReviewListResponse(BaseModel):
    items: list[FeedbackReviewView]
    next_cursor: str | None = None
    limitations: list[str] = Field(default_factory=list[str])
