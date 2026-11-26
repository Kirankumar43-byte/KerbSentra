from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

Severity = Literal["low", "medium", "high", "critical"]
RuleStatus = Literal["draft", "active", "disabled"]
AlertStatus = Literal["new", "investigating", "resolved", "false_positive"]
FeedbackLabel = Literal["true_positive", "false_positive", "benign_true_positive", "uncategorized"]
TestKind = Literal[
    "positive",
    "negative",
    "boundary",
    "duplicate",
    "out_of_order",
    "missing_field",
    "malformed",
    "timezone",
    "clock_skew",
]
DetectionResult = Literal["matched", "no_match", "not_evaluable", "suppressed"]


class MitreTechniqueInput(BaseModel):
    id: str = Field(min_length=4, max_length=16)
    name: str = Field(min_length=2, max_length=120)


class MitreTechniqueView(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    name: str


class DetectionTestView(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    version_id: uuid.UUID
    name: str
    kind: TestKind
    fixture_name: str
    expected: dict[str, Any]


class DetectionVersionView(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    rule_id: uuid.UUID
    version: str
    severity: Severity
    rationale: str
    false_positive_notes: str
    source_type: Literal["native", "sigma"]
    definition: dict[str, Any]
    sigma_source: str | None
    sigma_sha256: str | None
    provenance: dict[str, Any]
    mitre_techniques: list[MitreTechniqueView]
    enabled: bool
    published_at: datetime | None
    created_at: datetime
    tests: list[DetectionTestView]


class DetectionRuleView(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    key: str
    title: str
    description: str
    status: RuleStatus
    created_at: datetime
    updated_at: datetime
    versions: list[DetectionVersionView]
    latest_version: DetectionVersionView | None = None


class RuleListResponse(BaseModel):
    items: list[DetectionRuleView]


class ValidationResponse(BaseModel):
    valid: bool
    errors: list[str]


class RuleValidationRequest(BaseModel):
    source_type: Literal["native", "sigma"] = "native"
    definition: dict[str, Any] | None = None
    sigma_source: str | None = None
    mitre_techniques: list[MitreTechniqueInput] = Field(default_factory=list[MitreTechniqueInput])


class RuleCreateRequest(BaseModel):
    key: str = Field(pattern=r"^[A-Za-z0-9][A-Za-z0-9._-]{2,79}$")
    title: str = Field(min_length=3, max_length=200)
    description: str = Field(min_length=10, max_length=2000)
    severity: Severity
    rationale: str = Field(min_length=10, max_length=2000)
    false_positive_notes: str = Field(min_length=5, max_length=2000)
    source_type: Literal["native", "sigma"] = "native"
    definition: dict[str, Any] | None = None
    sigma_source: str | None = None
    mitre_techniques: list[MitreTechniqueInput] = Field(default_factory=list[MitreTechniqueInput])
    enabled: bool = False


class SigmaImportRequest(BaseModel):
    key: str = Field(pattern=r"^[A-Za-z0-9][A-Za-z0-9._-]{2,79}$")
    sigma_source: str = Field(min_length=20)
    enabled: bool = False


class RuleVersionCreateRequest(BaseModel):
    version: str = Field(pattern=r"^[0-9]+\.[0-9]+\.[0-9]+$")
    severity: Severity
    rationale: str = Field(min_length=10, max_length=2000)
    false_positive_notes: str = Field(min_length=5, max_length=2000)
    source_type: Literal["native", "sigma"] = "native"
    definition: dict[str, Any] | None = None
    sigma_source: str | None = None
    mitre_techniques: list[MitreTechniqueInput] = Field(default_factory=list[MitreTechniqueInput])
    enabled: bool = False


class RuleUpdateRequest(BaseModel):
    status: RuleStatus


class RuleTestRunView(BaseModel):
    test_id: uuid.UUID
    name: str
    kind: TestKind
    passed: bool
    result: DetectionResult
    reason: str | None
    alert_count: int


class RuleTestRunResponse(BaseModel):
    rule_id: uuid.UUID
    results: list[RuleTestRunView]


class ReplayRequest(BaseModel):
    rule_id: uuid.UUID | None = None
    version: str | None = Field(default=None, max_length=20)
    start: datetime | None = None
    end: datetime | None = None
    limit: int | None = Field(default=None, ge=1, le=50_000)


class ReplayRuleResult(BaseModel):
    rule_key: str
    version: str
    result: DetectionResult
    reason: str | None
    event_count: int
    match_count: int
    evidence_count: int
    alerts_created: int
    alerts_suppressed: int


class ReplayResponse(BaseModel):
    replay_id: str
    start: datetime
    end: datetime
    events_evaluated: int
    rules_evaluated: int
    alerts_created: int
    alerts_suppressed: int
    results: list[ReplayRuleResult]


class EvidenceEventView(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    occurred_at: datetime
    provider: str
    event_code: str
    action: str
    outcome: Literal["success", "failure", "unknown"]
    identity_name: str | None
    target_identity_name: str | None
    asset_name: str | None
    source_ip: str | None
    attributes: dict[str, Any]


class AlertEvidenceView(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    normalized_event_id: uuid.UUID
    role: str
    summary: dict[str, Any]
    event: EvidenceEventView


class AlertNoteView(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    alert_id: uuid.UUID
    author_id: uuid.UUID | None
    note: str
    created_at: datetime


class AlertFeedbackView(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    alert_id: uuid.UUID
    analyst_id: uuid.UUID | None
    label: FeedbackLabel
    reason: str | None
    created_at: datetime


class AlertView(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    rule_id: uuid.UUID
    detection_version_id: uuid.UUID
    dedupe_key: str
    group_key: str | None
    severity: Severity
    status: AlertStatus
    assigned_to: str | None
    title: str
    description: str
    identity_name: str | None
    target_identity_name: str | None
    asset_name: str | None
    source_ip: str | None
    occurred_at: datetime
    detected_at: datetime
    created_at: datetime
    updated_at: datetime
    mitre_techniques: list[MitreTechniqueView]
    detail: dict[str, Any]
    rule_key: str
    rule_version: str
    evidence: list[AlertEvidenceView]
    notes: list[AlertNoteView]
    feedback: list[AlertFeedbackView]


class AlertListResponse(BaseModel):
    items: list[AlertView]
    next_cursor: str | None = None


class AlertUpdateRequest(BaseModel):
    status: AlertStatus | None = None
    assigned_to: str | None = Field(default=None, max_length=256)


class AlertFeedbackRequest(BaseModel):
    label: FeedbackLabel
    reason: str | None = Field(default=None, max_length=2000)


class AlertNoteRequest(BaseModel):
    note: str = Field(min_length=1, max_length=4000)


CoverageCategory = Literal["covered", "partial", "untested", "missing_telemetry"]


class CoverageRuleView(BaseModel):
    rule_id: uuid.UUID
    rule_key: str
    version_id: uuid.UUID | None = None
    version: str | None = None
    category: CoverageCategory
    reason_code: str
    reason: str
    evidence_refs: list[str] = Field(default_factory=list[str])


class CoverageResponse(BaseModel):
    rules: int
    active_rules: int
    enabled_versions: int
    rule_tests: int
    mapped_rules: int
    unmapped_rules: int
    by_severity: dict[str, int]
    techniques: list[MitreTechniqueView]
    categories: dict[str, int] = Field(default_factory=dict[str, int])
    coverage_rules: list[CoverageRuleView] = Field(default_factory=list[CoverageRuleView])
    method_version: str = "phase10-coverage-v1"
    limitations: list[str]
