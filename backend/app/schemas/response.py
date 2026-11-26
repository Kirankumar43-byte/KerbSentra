from __future__ import annotations

import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

ResponseMode = Literal["simulation"]
PlaybookMode = Literal["simulation", "live"]
PlaybookActionType = Literal["disable_account", "lock_account", "block_ip", "revoke_sessions"]
ApprovalTargetType = Literal["identity", "asset", "ip_address", "session"]
ApprovalStatus = Literal["pending", "approved", "rejected", "expired", "consumed"]
ExecutionStatus = Literal["queued", "succeeded", "failed", "rolled_back"]


class PlaybookView(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    key: str
    title: str
    description: str
    mode: PlaybookMode
    action_type: PlaybookActionType
    enabled: bool
    created_at: datetime
    updated_at: datetime


class PlaybookListResponse(BaseModel):
    items: list[PlaybookView]
    limitations: list[str] = Field(default_factory=list)


class ResponseRequestCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    incident_id: uuid.UUID
    playbook_id: uuid.UUID
    target_type: ApprovalTargetType
    target_identifier: str = Field(min_length=1, max_length=255)
    environment_name: str = Field(min_length=1, max_length=128)
    reason: str = Field(min_length=1, max_length=4_000)


class ResponseApprovalView(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    incident_id: uuid.UUID
    playbook_id: uuid.UUID
    requested_by: uuid.UUID | None = None
    approved_by: uuid.UUID | None = None
    target_type: ApprovalTargetType
    target_identifier: str
    environment_name: str
    status: ApprovalStatus
    reason: str
    decided_at: datetime | None = None
    expires_at: datetime
    consumed_at: datetime | None = None
    created_at: datetime
    limitations: list[str] = Field(default_factory=list)


class ResponseRequestListResponse(BaseModel):
    items: list[ResponseApprovalView]
    next_cursor: str | None = None
    limitations: list[str] = Field(default_factory=list)


class ResponseDecisionRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    decision: Literal["approve", "reject"]
    note: str | None = Field(default=None, max_length=2_000)


class ResponseExecutionView(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    approval_id: uuid.UUID
    incident_id: uuid.UUID
    playbook_id: uuid.UUID
    mode: ResponseMode
    status: ExecutionStatus
    started_at: datetime
    finished_at: datetime | None = None
    result: dict[str, object] = Field(default_factory=dict)
    rollback_detail: dict[str, object] | None = None
    actor_user_id: uuid.UUID | None = None
    created_at: datetime
    limitations: list[str] = Field(default_factory=list)
