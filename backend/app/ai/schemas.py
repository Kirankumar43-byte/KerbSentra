from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from app.schemas.analytics import EvidenceRef

RecommendedActionType = Literal[
    "review_identity",
    "review_asset",
    "review_alert",
    "review_correlation",
    "collect_additional_telemetry",
    "escalate_to_analyst",
]


class MitreMapping(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    technique_id: str = Field(min_length=5, max_length=12, pattern=r"^T\d{4}(?:\.\d{3})?$")
    rationale: str = Field(min_length=1, max_length=600)


class RecommendedAction(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    type: RecommendedActionType
    rationale: str = Field(min_length=1, max_length=600)
    evidence_refs: list[str] = Field(default_factory=list[str], max_length=20)


class InvestigationOutput(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    summary: str = Field(min_length=1, max_length=1200)
    severity_rationale: str = Field(min_length=1, max_length=1600)
    evidence: list[EvidenceRef] = Field(min_length=1, max_length=50)
    mitre_mapping: list[MitreMapping] = Field(default_factory=list[MitreMapping], max_length=10)
    confidence: float = Field(ge=0.0, le=1.0)
    confidence_basis: str = Field(min_length=1, max_length=800)
    missing_evidence: list[str] = Field(default_factory=list[str], max_length=20)
    investigation_steps: list[str] = Field(default_factory=list[str], min_length=1, max_length=20)
    recommended_actions: list[RecommendedAction] = Field(
        default_factory=list[RecommendedAction], max_length=20
    )
    limitations: list[str] = Field(default_factory=list[str], min_length=1, max_length=20)
