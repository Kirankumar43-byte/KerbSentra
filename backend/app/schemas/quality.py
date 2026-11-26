from __future__ import annotations

import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

QualityStatus = Literal["passed", "needs_review", "invalid_output", "unavailable"]


class QualityCheckItem(BaseModel):
    code: str
    passed: bool
    detail: str


class QualityCheckResultView(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    run_id: uuid.UUID
    method_version: str
    status: QualityStatus
    checks: list[QualityCheckItem]
    recommendations: list[str] = Field(default_factory=list[str])
    created_at: datetime
    limitations: list[str] = Field(default_factory=list[str])


class QualityCheckListResponse(BaseModel):
    items: list[QualityCheckResultView]
    next_cursor: str | None = None
    limitations: list[str] = Field(default_factory=list[str])
