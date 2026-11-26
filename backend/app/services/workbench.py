from __future__ import annotations

import uuid
from typing import Any, Literal, cast

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.config import get_settings
from app.core.errors import AppError
from app.core.time import utc_now
from app.detections import evaluate_definition, load_fixture_case
from app.models import (
    Alert,
    AlertFeedback,
    DetectionFeedbackReview,
    DetectionRule,
    DetectionVersion,
    EventSource,
    TelemetryHealth,
)
from app.schemas.detections import CoverageCategory, CoverageRuleView
from app.schemas.workbench import (
    DetectionWorkbenchResponse,
    FeedbackReviewCreateRequest,
    FeedbackReviewListResponse,
    FeedbackReviewView,
    TelemetryContextView,
)
from app.services.audit import write_audit
from app.services.telemetry import build_gaps_response, list_latest_health

settings = get_settings()

_COVERAGE_LIMITATIONS = [
    "Coverage is derived from committed fixtures and stored telemetry health.",
    "Category checks never execute live detections and never change rules.",
    "Stale telemetry is treated as missing telemetry.",
]

_WORK_LIMITATIONS = [
    "Workbench joins are read-only and do not change detection state.",
    "Feedback reviews record analyst decisions and never mutate detection rules.",
]


_SOURCE_TYPE_MAP = {
    "security": "windows_event_log",
    "sysmon": "sysmon",
    "wazuh": "wazuh",
}


def _source_names(definition: dict[str, Any], version: DetectionVersion) -> list[str]:
    values = definition.get("required_sources")
    if isinstance(values, list) and values:
        source_values = cast(list[object], values)
        return sorted({_SOURCE_TYPE_MAP.get(str(value), str(value)) for value in source_values})
    mapped = _SOURCE_TYPE_MAP.get(version.source_type, version.source_type)
    return [mapped]


def _evaluate_test(version: DetectionVersion, test: Any) -> bool:
    try:
        events = load_fixture_case(test.fixture_name)
    except (KeyError, ValueError):
        return False
    outcome = evaluate_definition(version.definition, events, detected_at=utc_now())
    expected = dict(test.expected)
    if "alert" in expected:
        return outcome.result == ("matched" if expected["alert"] else "no_match")
    if expected.get("not_evaluable"):
        return outcome.result == "not_evaluable"
    if expected.get("ignored"):
        return outcome.result != "matched"
    return False


def _health_by_source(
    rows: list[tuple[TelemetryHealth, EventSource]],
) -> dict[str, tuple[TelemetryHealth, EventSource]]:
    result: dict[str, tuple[TelemetryHealth, EventSource]] = {}
    for health, source in rows:
        result.setdefault(source.source_type, (health, source))
    return result


def _telemetry_problem(
    sources: list[str],
    health_rows: dict[str, tuple[TelemetryHealth, EventSource]],
) -> tuple[str, str, list[str]] | None:
    evidence: list[str] = []
    problems: list[tuple[str, str]] = []
    now = utc_now()
    for source_type in sources:
        value = health_rows.get(source_type)
        if value is None:
            problems.append((source_type, "source_not_configured"))
            continue
        health, _source = value
        evidence.append(f"health:{health.id}")
        if health.status in {"no_data", "degraded"}:
            problems.append((source_type, health.status))
            continue
        last_event_at = health.last_event_at
        if last_event_at is None:
            problems.append((source_type, "no_recent_events"))
            continue
        if (now - last_event_at).total_seconds() > settings.telemetry_stale_after_seconds:
            problems.append((source_type, "stale_telemetry"))
    if not problems:
        return None
    sorted_problems = sorted(problems)
    source_type, reason_code = sorted_problems[0]
    return (
        reason_code,
        f"Required source {source_type} is unavailable or stale.",
        evidence,
    )


async def build_coverage_details(
    session: AsyncSession,
) -> tuple[dict[str, int], list[CoverageRuleView]]:
    rules = list(
        (
            await session.execute(
                select(DetectionRule).options(
                    selectinload(DetectionRule.versions).selectinload(DetectionVersion.tests)
                )
            )
        ).scalars()
    )
    health_rows = _health_by_source(await list_latest_health(session))
    categories: dict[str, int] = {
        "covered": 0,
        "partial": 0,
        "untested": 0,
        "missing_telemetry": 0,
    }
    views: list[CoverageRuleView] = []

    for rule in sorted(rules, key=lambda item: item.key):
        versions = [version for version in rule.versions if version.enabled]
        active = max(
            versions,
            key=lambda item: (item.published_at or item.created_at, item.version),
            default=None,
        )
        evidence_refs = [f"rule:{rule.id}"]
        if active is None:
            category: CoverageCategory = "untested"
            reason_code = "no_active_version"
            reason = "No enabled detection version is available."
        else:
            evidence_refs.append(f"version:{active.id}")
            required_sources = _source_names(dict(active.definition), active)
            telemetry_problem = _telemetry_problem(required_sources, health_rows)
            tests = sorted(active.tests, key=lambda item: item.name)
            evidence_refs.extend(f"test:{test.id}" for test in tests)
            has_positive = any(
                test.kind == "positive" and dict(test.expected).get("alert") is True
                for test in tests
            )
            has_negative = any(
                test.kind == "negative" and dict(test.expected).get("alert") is False
                for test in tests
            )
            has_mitre = bool(active.mitre_techniques)
            tests_pass = all(_evaluate_test(active, test) for test in tests) if tests else False
            if telemetry_problem is not None:
                category = "missing_telemetry"
                reason_code, reason, health_refs = telemetry_problem
                evidence_refs.extend(health_refs)
            elif not tests:
                category = "untested"
                reason_code = "no_committed_tests"
                reason = "The active version has no committed fixture tests."
            elif not has_positive or not has_negative:
                category = "partial"
                reason_code = "missing_fixture_expectations"
                reason = "The active version lacks positive or negative fixture expectations."
            elif not tests_pass:
                category = "partial"
                reason_code = "fixture_test_failed"
                reason = "At least one committed fixture expectation did not pass."
            elif not has_mitre:
                category = "partial"
                reason_code = "missing_mitre_mapping"
                reason = "The active version has no MITRE technique mapping."
            else:
                category = "covered"
                reason_code = "covered"
                reason = "Committed fixtures pass and required telemetry is active."
        categories[category] += 1
        views.append(
            CoverageRuleView(
                rule_id=rule.id,
                rule_key=rule.key,
                version_id=active.id if active is not None else None,
                version=active.version if active is not None else None,
                category=category,
                reason_code=reason_code,
                reason=reason,
                evidence_refs=sorted(set(evidence_refs)),
            )
        )
    return dict(sorted(categories.items())), views


async def _rule_snapshot(session: AsyncSession, alert: Alert) -> tuple[str, str | None]:
    row = (
        await session.execute(
            select(DetectionRule.key, DetectionVersion.version)
            .join(DetectionVersion, DetectionVersion.rule_id == DetectionRule.id)
            .where(DetectionVersion.id == alert.detection_version_id)
        )
    ).one_or_none()
    if row is None:
        fallback = await session.get(DetectionRule, alert.rule_id)
        return fallback.key if fallback is not None else "unknown", None
    return str(row[0]), str(row[1])


def _review_view(
    review: DetectionFeedbackReview,
    feedback: AlertFeedback,
    rule_key: str,
    rule_version: str | None,
    version_id: uuid.UUID,
) -> FeedbackReviewView:
    return FeedbackReviewView(
        id=review.id,
        feedback_id=review.feedback_id,
        alert_id=feedback.alert_id,
        feedback_label=feedback.label,
        feedback_reason=feedback.reason,
        rule_key=rule_key,
        rule_version=rule_version,
        version_id=version_id,
        status=cast(
            Literal["open", "reviewed", "rule_change_proposed", "closed_no_change"], review.status
        ),
        reason=review.reason,
        reviewed_by=review.reviewed_by,
        created_at=review.created_at,
        updated_at=review.updated_at,
    )


async def list_feedback_reviews(
    session: AsyncSession, *, limit: int, cursor: str | None
) -> FeedbackReviewListResponse:
    try:
        offset = int(cursor or "0")
    except ValueError:
        offset = 0
    if offset < 0:
        offset = 0
    feedback_rows = list(
        (
            await session.execute(
                select(AlertFeedback)
                .where(AlertFeedback.label.in_(["false_positive", "benign_true_positive"]))
                .order_by(AlertFeedback.created_at.desc(), AlertFeedback.id.desc())
                .offset(offset)
                .limit(limit + 1)
            )
        ).scalars()
    )
    items: list[FeedbackReviewView] = []
    for feedback in feedback_rows[:limit]:
        alert = await session.get(Alert, feedback.alert_id)
        if alert is None:
            continue
        rule_key, rule_version = await _rule_snapshot(session, alert)
        review = await session.scalar(
            select(DetectionFeedbackReview).where(
                DetectionFeedbackReview.feedback_id == feedback.id
            )
        )
        if review is None:
            review = DetectionFeedbackReview(
                id=feedback.id,
                feedback_id=feedback.id,
                rule_key=rule_key,
                rule_version=rule_version,
                status="open",
                created_at=feedback.created_at,
                updated_at=feedback.created_at,
            )
        items.append(
            _review_view(review, feedback, rule_key, rule_version, alert.detection_version_id)
        )
    return FeedbackReviewListResponse(
        items=items,
        next_cursor=str(offset + limit) if len(feedback_rows) > limit else None,
        limitations=[*_WORK_LIMITATIONS],
    )


async def record_feedback_review(
    session: AsyncSession,
    *,
    feedback_id: uuid.UUID,
    payload: FeedbackReviewCreateRequest,
    reviewer_id: uuid.UUID,
    source_ip: str | None,
) -> FeedbackReviewView:
    feedback = await session.get(AlertFeedback, feedback_id)
    if feedback is None:
        raise AppError(404, "workbench.feedback_not_found", "feedback was not found")
    alert = await session.get(Alert, feedback.alert_id)
    if alert is None:
        raise AppError(404, "workbench.alert_not_found", "alert was not found")
    rule_key, rule_version = await _rule_snapshot(session, alert)
    review = await session.scalar(
        select(DetectionFeedbackReview).where(DetectionFeedbackReview.feedback_id == feedback_id)
    )
    now = utc_now()
    if review is None:
        review = DetectionFeedbackReview(
            feedback_id=feedback_id,
            rule_key=rule_key,
            rule_version=rule_version,
            status=payload.decision,
            reason=payload.reason,
            reviewed_by=reviewer_id,
            created_at=now,
            updated_at=now,
        )
        session.add(review)
    else:
        review.status = payload.decision
        review.reason = payload.reason
        review.reviewed_by = reviewer_id
        review.rule_key = rule_key
        review.rule_version = rule_version
        review.updated_at = now
    await write_audit(
        session,
        action="detection.feedback_review_recorded",
        actor_user_id=reviewer_id,
        target_type="alert_feedback",
        target_id=feedback_id,
        source_ip=source_ip,
        context={"decision": payload.decision, "rule_key": rule_key},
    )
    await session.commit()
    return _review_view(review, feedback, rule_key, rule_version, alert.detection_version_id)


async def build_workbench(session: AsyncSession) -> DetectionWorkbenchResponse:
    categories, coverage_rules = await build_coverage_details(session)
    gaps = await build_gaps_response(session)
    reviews = await list_feedback_reviews(session, limit=100, cursor=None)
    affected: dict[str, set[str]] = {}
    for item in coverage_rules:
        rule_key = str(item.rule_key)
        version_id = item.version_id
        if version_id is None:
            continue
        version = await session.get(DetectionVersion, version_id)
        if version is None:
            continue
        for source_type in _source_names(dict(version.definition), version):
            affected.setdefault(source_type, set()).add(rule_key)
    telemetry_context: list[TelemetryContextView] = []
    for gap in gaps.gaps:
        status = gap.gap_type if gap.gap_type in {"no_data", "degraded", "stale"} else "missing"
        telemetry_context.append(
            TelemetryContextView(
                source_id=None,
                source_name=gap.source_name,
                source_type=gap.source_type,
                status=status,
                gap_type=gap.gap_type,
                affected_rules=sorted(affected.get(gap.source_type, set())),
                observed_at=gap.observed_at,
            )
        )
    telemetry_context.sort(
        key=lambda item: (item.source_type, item.source_name or "", item.gap_type)
    )
    return DetectionWorkbenchResponse(
        coverage_categories=categories,
        coverage_rules=[item.model_dump(mode="json") for item in coverage_rules],
        telemetry_gaps=telemetry_context,
        feedback_reviews=reviews.items,
        limitations=[*_COVERAGE_LIMITATIONS, *_WORK_LIMITATIONS, *gaps.limitations],
    )
