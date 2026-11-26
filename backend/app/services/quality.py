from __future__ import annotations

import uuid
from typing import Any, Literal, cast

from pydantic import ValidationError
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.ai.context import build_context
from app.ai.schemas import InvestigationOutput
from app.core.config import get_settings
from app.core.errors import AppError
from app.core.rate_limit import enforce_ai_rate_limit
from app.models import InvestigationQualityReview, InvestigationRun
from app.schemas.quality import (
    QualityCheckItem,
    QualityCheckListResponse,
    QualityCheckResultView,
    QualityStatus,
)
from app.services.audit import write_audit
from app.services.detections import VALID_MITRE_TECHNIQUES

settings = get_settings()

_METHOD_VERSION = "phase10-quality-v1"
_LIMITATIONS = [
    "Quality checks are deterministic and do not invoke an AI provider.",
    (
        "Quality output is untrusted and never creates evidence, alerts, incidents, rules, "
        "or response actions."
    ),
]

_RECOMMENDATIONS = {
    (
        "collect_additional_telemetry"
    ): "Collect additional telemetry before relying on this investigation.",
    "review_identity": "Review the identity through the existing analyst workflow.",
    "review_asset": "Review the asset through the existing analyst workflow.",
    "review_alert": "Review the related alert through the existing analyst workflow.",
    "review_correlation": "Review the related correlation through the existing analyst workflow.",
    "escalate_to_analyst": "Escalate the investigation to a human analyst.",
    "lower_confidence": "Lower stated confidence or collect additional supporting telemetry.",
    "verify_evidence_references": "Verify every evidence reference against the stored context.",
    "correct_mitre_mapping": "Correct MITRE technique identifiers before using this output.",
    (
        "document_missing_evidence"
    ): "Document missing evidence explicitly instead of supplying details.",
    "add_limitations": "Include explicit limitations with the investigation output.",
}


def _check(code: str, passed: bool, detail: str) -> QualityCheckItem:
    return QualityCheckItem(code=code, passed=passed, detail=detail)


def _view(row: InvestigationQualityReview) -> QualityCheckResultView:
    result = dict(row.result)
    checks = [
        QualityCheckItem.model_validate(item)
        for item in result.get("checks", [])
        if isinstance(item, dict)
    ]
    limitations = [str(item) for item in result.get("limitations", []) if isinstance(item, str)]
    return QualityCheckResultView(
        id=row.id,
        run_id=row.run_id,
        method_version=row.method_version,
        status=cast(QualityStatus, row.status),
        checks=checks,
        recommendations=list(row.recommendations),
        created_at=row.created_at,
        limitations=limitations or list(_LIMITATIONS),
    )


async def list_quality_checks(
    session: AsyncSession, *, run_id: uuid.UUID | None, limit: int, cursor: str | None
) -> QualityCheckListResponse:
    try:
        offset = int(cursor or "0")
    except ValueError:
        offset = 0
    if offset < 0:
        offset = 0
    query = select(InvestigationQualityReview).order_by(
        InvestigationQualityReview.created_at.desc(), InvestigationQualityReview.id.desc()
    )
    if run_id is not None:
        query = query.where(InvestigationQualityReview.run_id == run_id)
    rows = list((await session.execute(query.offset(offset).limit(limit + 1))).scalars())
    return QualityCheckListResponse(
        items=[_view(row) for row in rows[:limit]],
        next_cursor=str(offset + limit) if len(rows) > limit else None,
        limitations=list(_LIMITATIONS),
    )


def _terminal_status(checks: list[QualityCheckItem], status: QualityStatus) -> QualityStatus:
    if status in {"invalid_output", "unavailable"}:
        return status
    return "passed" if all(item.passed for item in checks) else "needs_review"


def _recommendations(
    checks: list[QualityCheckItem], output: InvestigationOutput | None
) -> list[str]:
    failed = {item.code for item in checks if not item.passed}
    recommendation_codes: list[str] = []
    if "required_output_fields" in failed:
        recommendation_codes.append("document_missing_evidence")
    if "supported_evidence_references" in failed or "no_invented_events" in failed:
        recommendation_codes.append("verify_evidence_references")
    if "valid_mitre_ids" in failed:
        recommendation_codes.append("correct_mitre_mapping")
    if "confidence_versus_sufficiency" in failed:
        recommendation_codes.append("lower_confidence")
    if "explicit_missing_evidence" in failed:
        recommendation_codes.extend(["document_missing_evidence", "collect_additional_telemetry"])
    if "limitations_present" in failed:
        recommendation_codes.append("add_limitations")
    if "non_executing_recommendations" in failed:
        recommendation_codes.append("escalate_to_analyst")
    if output is not None:
        for action in output.recommended_actions:
            code = str(action.type)
            if code in _RECOMMENDATIONS and code not in recommendation_codes:
                recommendation_codes.append(code)
    if not recommendation_codes:
        recommendation_codes.append("escalate_to_analyst")
    return list(dict.fromkeys(recommendation_codes))


def _check_output(
    output: InvestigationOutput, context: Any, sufficiency: str
) -> list[QualityCheckItem]:
    catalog = {(item.type, item.id) for item in context.evidence_catalog}
    catalog_ids = {item.id for item in context.evidence_catalog}
    checks = [
        _check("required_output_fields", True, "Stored output matches the Phase 8 output schema."),
        _check(
            "supported_evidence_references",
            all((item.type, item.id) in catalog for item in output.evidence),
            "Evidence references must exist in the regenerated allowlisted context.",
        ),
        _check(
            "no_invented_events",
            all((item.type, item.id) in catalog for item in output.evidence if item.type == "event")
            and all(
                ref in catalog_ids
                for action in output.recommended_actions
                for ref in action.evidence_refs
            ),
            "No event or identifier may be supplied outside stored context.",
        ),
        _check(
            "valid_mitre_ids",
            all(item.technique_id in VALID_MITRE_TECHNIQUES for item in output.mitre_mapping),
            "MITRE technique identifiers must come from the known catalog.",
        ),
        _check(
            "confidence_versus_sufficiency",
            not (sufficiency in {"insufficient", "limited"} and output.confidence > 0.5),
            "High confidence is not accepted when telemetry sufficiency is low.",
        ),
        _check(
            "explicit_missing_evidence",
            bool(output.missing_evidence) or sufficiency == "strong",
            "Missing evidence must be explicit rather than narrated.",
        ),
        _check(
            "limitations_present",
            bool(output.limitations),
            "Stored output must state limitations explicitly.",
        ),
        _check(
            "non_executing_recommendations",
            all(
                str(action.type)
                in {
                    "review_identity",
                    "review_asset",
                    "review_alert",
                    "review_correlation",
                    "collect_additional_telemetry",
                    "escalate_to_analyst",
                }
                for action in output.recommended_actions
            ),
            "Recommended actions must be advisory only.",
        ),
    ]
    return checks


def _terminal_checks(status: str, detail: str) -> list[QualityCheckItem]:
    code = "run_status" if status in {"unavailable", "invalid_output"} else "ai_disabled"
    return [_check(code, False, detail)]


async def run_quality_check(
    session: AsyncSession,
    *,
    run_id: uuid.UUID,
    actor_id: uuid.UUID,
    source_ip: str | None,
) -> QualityCheckResultView:
    await enforce_ai_rate_limit(str(actor_id), "quality_check")
    run = await session.get(InvestigationRun, run_id)
    if run is None:
        raise AppError(404, "quality.run_not_found", "investigation run was not found")

    output: InvestigationOutput | None = None
    checks: list[QualityCheckItem]
    status: QualityStatus
    if not settings.ai_enabled:
        status = "unavailable"
        checks = _terminal_checks("ai_disabled", "AI investigations are disabled in configuration.")
    elif run.status == "unavailable":
        status = "unavailable"
        checks = _terminal_checks("unavailable", "The stored investigation was unavailable.")
    elif run.status == "invalid_output" or not isinstance(run.response, dict):
        status = "invalid_output"
        checks = _terminal_checks("invalid_output", "The stored investigation output was invalid.")
    else:
        try:
            output = InvestigationOutput.model_validate(run.response)
        except ValidationError:
            status = "invalid_output"
            checks = _terminal_checks(
                "invalid_output", "The stored investigation output did not match the schema."
            )
        else:
            try:
                context = await build_context(
                    session,
                    subject_type=cast(Literal["identity", "asset"], run.subject_type),
                    subject_id=run.subject_id,
                    focus=None,
                )
            except AppError:
                status = "unavailable"
                checks = _terminal_checks(
                    "unavailable", "The stored context could not be regenerated."
                )
            else:
                risk = cast(dict[str, Any] | None, context.request_payload.get("risk"))
                sufficiency = (
                    str(risk.get("sufficiency", "insufficient"))
                    if risk is not None
                    else "insufficient"
                )
                checks = _check_output(output, context, sufficiency)
                status = _terminal_status(checks, "passed")

    recommendations = _recommendations(checks, output)
    result: dict[str, Any] = {
        "method_version": _METHOD_VERSION,
        "status": status,
        "checks": [item.model_dump(mode="json") for item in checks],
        "limitations": list(_LIMITATIONS),
        "executed_actions": [],
    }
    review = await session.scalar(
        select(InvestigationQualityReview).where(
            InvestigationQualityReview.run_id == run_id,
            InvestigationQualityReview.method_version == _METHOD_VERSION,
        )
    )
    if review is None:
        review = InvestigationQualityReview(
            run_id=run_id,
            method_version=_METHOD_VERSION,
            status=status,
            result=result,
            recommendations=recommendations,
        )
        session.add(review)
    else:
        review.status = status
        review.result = result
        review.recommendations = recommendations
    await write_audit(
        session,
        action="investigation.quality_check_created",
        actor_user_id=actor_id,
        target_type="investigation_run",
        target_id=run_id,
        source_ip=source_ip,
        context={"status": status, "method_version": _METHOD_VERSION},
    )
    await session.commit()
    return _view(review)
