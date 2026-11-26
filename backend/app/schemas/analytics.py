from __future__ import annotations

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

RiskCategory = Literal["Low", "Guarded", "Elevated", "High", "Critical"]
RiskStatus = Literal["observed", "potential", "unknown", "insufficient_telemetry"]
Sufficiency = Literal["insufficient", "limited", "moderate", "strong"]
BaselineSufficiency = Literal["insufficient", "sufficient"]
EvidenceType = Literal[
    "event", "alert", "identity", "asset", "correlation", "privilege_observation"
]
GraphBasis = Literal["observed", "inferred"]
Strength = Literal["low", "moderate", "high"]
NodeType = Literal["identity", "asset", "alert", "event", "privilege_observation"]


class EvidenceRef(BaseModel):
    type: EvidenceType
    id: str


class RiskIndicatorView(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    key: str
    label: str
    contribution: int
    reason: str
    evidence: list[EvidenceRef] = Field(default_factory=list[EvidenceRef])
    observation_kind: Literal["observed", "potential"]


class RiskSnapshotView(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    score: int
    category: RiskCategory
    status: RiskStatus
    sufficiency: Sufficiency
    calculation_version: str
    config_hash: str
    window_start: datetime | None
    window_end: datetime | None
    evidence_count: int
    calculated_at: datetime
    indicators: list[RiskIndicatorView] = Field(default_factory=list[RiskIndicatorView])


class RiskOverviewItem(BaseModel):
    identity_id: str
    identity_name: str
    data_class: str
    score: int
    category: RiskCategory
    status: RiskStatus
    sufficiency: Sufficiency
    calculated_at: datetime | None
    top_indicators: list[str] = Field(default_factory=list[str])


class RiskOverviewResponse(BaseModel):
    items: list[RiskOverviewItem]
    next_cursor: str | None = None
    limitations: list[str] = Field(default_factory=list[str])


class IdentityRiskProfileView(BaseModel):
    identity_id: str
    identity_source: str
    display_name: str
    account_name: str
    privileged_status: Literal["verified", "unknown"]
    associated_assets: list[str] = Field(default_factory=list[str])
    related_alert_count: int
    related_event_count: int
    current_score: int
    current_category: RiskCategory
    risk_status: RiskStatus
    sufficiency: Sufficiency
    calculation_version: str
    config_hash: str
    last_calculated_at: datetime | None
    last_activity_at: datetime | None
    data_class: str
    data_source: str
    indicators: list[RiskIndicatorView] = Field(default_factory=list[RiskIndicatorView])
    history: list[RiskSnapshotView] = Field(default_factory=list[RiskSnapshotView])
    evidence: list[EvidenceRef] = Field(default_factory=list[EvidenceRef])
    limitations: list[str] = Field(default_factory=list[str])


class CorrelationEvidenceView(BaseModel):
    record_type: str
    record_id: str
    role: str
    summary: dict[str, Any] = Field(default_factory=dict)


class CorrelationView(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    rule_id: str
    rule_version: str
    basis: GraphBasis
    strength: Strength
    identity_id: str | None
    target_identity_id: str | None
    asset_id: str | None
    window_start: datetime
    window_end: datetime
    identifiers: dict[str, Any] = Field(default_factory=dict)
    summary: str
    evidence_count: int
    data_class: str
    created_at: datetime
    evidence: list[CorrelationEvidenceView] = Field(default_factory=list[CorrelationEvidenceView])


class CorrelationListResponse(BaseModel):
    items: list[CorrelationView]
    next_cursor: str | None = None
    limitations: list[str] = Field(default_factory=list[str])


class GraphNodeView(BaseModel):
    id: str
    type: NodeType
    label: str
    risk_category: RiskCategory | None = None
    data_class: str
    details: dict[str, Any] = Field(default_factory=dict)


class GraphEdgeView(BaseModel):
    id: str
    source: str
    target: str
    label: str
    basis: GraphBasis
    strength: Strength
    rule_id: str
    correlation_id: str
    evidence_count: int
    window_start: datetime
    window_end: datetime


class GraphResponse(BaseModel):
    nodes: list[GraphNodeView]
    edges: list[GraphEdgeView]
    limitations: list[str] = Field(default_factory=list[str])


class TimelineEntryView(BaseModel):
    method_version: str
    source_event_id: str
    event_id: str
    occurred_at: datetime | None
    display_occurred_at: str | None
    display_timezone: str
    alert_ids: list[str] = Field(default_factory=list[str])
    identity_id: str | None
    identity_name: str | None
    asset_id: str | None
    asset_name: str | None
    event_source: str
    event_code: str
    action: str
    outcome: str
    severity: str | None
    detection_reference: str | None
    correlation_ids: list[str] = Field(default_factory=list[str])
    evidence_summary: str
    timestamp_reliability: Literal["reliable", "clock_skew", "missing"]
    clock_skew_seconds: float | None
    data_class: str


class TimelineResponse(BaseModel):
    items: list[TimelineEntryView]
    next_cursor: str | None = None
    limitations: list[str] = Field(default_factory=list[str])
    reconstructed_sequence_not_proven_attack_chain: bool = True


class BehaviorAnomalyView(BaseModel):
    id: str
    identity_id: str
    identity_name: str
    feature: str
    method: str
    method_version: str
    analysis_start: datetime
    analysis_end: datetime
    observed: dict[str, Any]
    comparison: dict[str, Any]
    reason: str
    sufficiency: BaselineSufficiency
    evidence: list[EvidenceRef] = Field(default_factory=list[EvidenceRef])
    data_class: str
    detected_at: datetime
    result_type: Literal["statistical"] = "statistical"


class BehaviorAnomalyListResponse(BaseModel):
    items: list[BehaviorAnomalyView]
    next_cursor: str | None = None
    limitations: list[str] = Field(default_factory=list[str])


class PrivilegeExposureView(BaseModel):
    identity_id: str
    identity_name: str | None
    privilege_status: Literal["verified", "unknown"]
    privilege_basis: list[EvidenceRef] = Field(default_factory=list[EvidenceRef])
    privilege_tier: str | None
    assessment: str
    related_asset_ids: list[str] = Field(default_factory=list[str])
    related_event_ids: list[str] = Field(default_factory=list[str])
    related_alert_ids: list[str] = Field(default_factory=list[str])
    risk_score: int | None
    risk_category: RiskCategory | None
    data_class: str
    method_version: str


class PrivilegeExposureListResponse(BaseModel):
    items: list[PrivilegeExposureView]
    next_cursor: str | None = None
    limitations: list[str] = Field(default_factory=list[str])


class AnalyticsOperationResult(BaseModel):
    action: str
    scope: str
    identities_processed: int
    records_created: int
    limitations: list[str] = Field(default_factory=list[str])


class IdentityInvestigationView(BaseModel):
    identity_id: str
    identity_name: str
    risk: IdentityRiskProfileView
    correlations: list[CorrelationView] = Field(default_factory=list[CorrelationView])
    timeline: list[TimelineEntryView] = Field(default_factory=list[TimelineEntryView])
    anomalies: list[BehaviorAnomalyView] = Field(default_factory=list[BehaviorAnomalyView])
    privilege: PrivilegeExposureView
    limitations: list[str] = Field(default_factory=list[str])


class AssetInvestigationView(BaseModel):
    asset_id: str
    asset_name: str
    correlations: list[CorrelationView] = Field(default_factory=list[CorrelationView])
    timeline: list[TimelineEntryView] = Field(default_factory=list[TimelineEntryView])
    limitations: list[str] = Field(default_factory=list[str])
