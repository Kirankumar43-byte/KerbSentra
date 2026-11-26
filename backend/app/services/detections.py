from __future__ import annotations

import base64
import json
import re
import uuid
from datetime import UTC, datetime, timedelta
from typing import Any, Literal, cast

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.config import get_settings
from app.core.errors import AppError
from app.core.rate_limit import enforce_detection_rate_limit
from app.core.time import utc_now
from app.detections import (
    dedupe_key as build_dedupe_key,
)
from app.detections import (
    evaluate_definition,
    validate_definition,
)
from app.detections import (
    group_key as build_group_key,
)
from app.models import (
    Alert,
    AlertEvidence,
    DetectionEvaluation,
    DetectionRule,
    DetectionTest,
    DetectionVersion,
    NormalizedEvent,
)
from app.schemas.detections import (
    AlertEvidenceView,
    AlertView,
    CoverageResponse,
    DetectionResult,
    DetectionRuleView,
    DetectionTestView,
    DetectionVersionView,
    EvidenceEventView,
    MitreTechniqueView,
    ReplayRequest,
    ReplayResponse,
    ReplayRuleResult,
    RuleCreateRequest,
    RuleListResponse,
    RuleStatus,
    RuleTestRunResponse,
    RuleTestRunView,
    RuleUpdateRequest,
    RuleValidationRequest,
    RuleVersionCreateRequest,
    Severity,
    SigmaImportRequest,
    TestKind,
    ValidationResponse,
)
from app.services.audit import write_audit
from app.services.normalization import canonical_json_bytes
from app.services.sigma import validate_sigma

settings = get_settings()

_ATTACK_NAMES = {
    "T1110": "Brute Force",
    "T1110.001": "Password Guessing",
    "T1110.003": "Password Spraying",
    "T1110.004": "Credential Stuffing",
    "T1136": "Create Account",
    "T1136.001": "Local Account",
    "T1098": "Account Manipulation",
    "T1558": "Steal or Forge Kerberos Tickets",
    "T1059.001": "PowerShell",
    "T1021": "Remote Services",
    "T1078": "Valid Accounts",
    "T1562": "Impair Defenses",
}
VALID_MITRE_TECHNIQUES = frozenset(_ATTACK_NAMES)
_TECHNIQUE_PATTERN = re.compile(r"^T\d{4}(?:\.\d{3})?$")
_LIMITATIONS = [
    "Detections only evaluate stored normalized events.",
    "No live Wazuh manager or agent is connected in this phase.",
    "Signals are deterministic findings, not confirmed incidents.",
    "Identity and asset references remain text until later phases.",
    "Sigma support is limited to the documented subset.",
]


def _mitre_views(techniques: list[dict[str, Any]]) -> list[MitreTechniqueView]:
    return [MitreTechniqueView(id=item["id"], name=item["name"]) for item in techniques]


def _test_view(test: DetectionTest) -> DetectionTestView:
    return DetectionTestView(
        id=test.id,
        version_id=test.version_id,
        name=test.name,
        kind=cast(TestKind, test.kind),
        fixture_name=test.fixture_name,
        expected=dict(test.expected),
    )


def _version_view(version: DetectionVersion) -> DetectionVersionView:
    return DetectionVersionView(
        id=version.id,
        rule_id=version.rule_id,
        version=version.version,
        severity=cast(Severity, version.severity),
        rationale=version.rationale,
        false_positive_notes=version.false_positive_notes,
        source_type=cast(Literal["native", "sigma"], version.source_type),
        definition=dict(version.definition),
        sigma_source=version.sigma_source,
        sigma_sha256=version.sigma_sha256,
        provenance=dict(version.provenance),
        mitre_techniques=_mitre_views(version.mitre_techniques),
        enabled=version.enabled,
        published_at=version.published_at,
        created_at=version.created_at,
        tests=[_test_view(test) for test in version.tests],
    )


def _rule_view(rule: DetectionRule) -> DetectionRuleView:
    versions = [_version_view(version) for version in rule.versions]
    latest = max(
        versions,
        key=lambda item: (item.created_at, item.version),
        default=None,
    )
    return DetectionRuleView(
        id=rule.id,
        key=rule.key,
        title=rule.title,
        description=rule.description,
        status=cast(RuleStatus, rule.status),
        created_at=rule.created_at,
        updated_at=rule.updated_at,
        versions=versions,
        latest_version=latest,
    )


def _validate_mitre(techniques: list[Any]) -> list[dict[str, str]]:
    if not techniques:
        raise AppError(
            400,
            "detection.mitre_required",
            "at least one validated ATT&CK technique is required",
        )
    validated: list[dict[str, str]] = []
    seen: set[str] = set()
    for item in techniques:
        identifier = getattr(item, "id", None)
        name = getattr(item, "name", None)
        if not isinstance(identifier, str) or not _TECHNIQUE_PATTERN.fullmatch(identifier):
            raise AppError(400, "detection.invalid_mitre", "invalid ATT&CK technique id")
        if identifier not in _ATTACK_NAMES:
            raise AppError(
                400,
                "detection.invalid_mitre",
                "ATT&CK technique id is not in the validated catalog",
            )
        if (
            not isinstance(name, str)
            or name.strip().casefold() != _ATTACK_NAMES[identifier].casefold()
        ):
            raise AppError(
                400,
                "detection.invalid_mitre",
                "ATT&CK technique name does not match the validated catalog",
            )
        if identifier in seen:
            continue
        seen.add(identifier)
        validated.append({"id": identifier, "name": _ATTACK_NAMES[identifier]})
    return validated


def _definition_size(definition: dict[str, Any]) -> int:
    return len(canonical_json_bytes(definition))


def _prepare_material(
    *,
    source_type: str,
    definition: dict[str, Any] | None,
    sigma_source: str | None,
    techniques: list[Any],
    actor_id: uuid.UUID | None,
) -> tuple[dict[str, Any], str | None, str | None, dict[str, Any], list[dict[str, str]]]:
    if source_type == "sigma":
        if not sigma_source:
            raise AppError(400, "detection.sigma_required", "sigma source text is required")
        validation = validate_sigma(sigma_source)
        if not validation.valid:
            raise AppError(
                422,
                "detection.sigma_invalid",
                "sigma rule failed validation",
                details=[{"code": code} for code in validation.errors],
            )
        if not techniques:
            techniques = [
                {"id": item["id"], "name": item["name"]} for item in validation.mitre_techniques
            ]
        return (
            validation.definition,
            sigma_source,
            validation.sha256,
            validation.provenance,
            _validate_mitre(techniques),
        )
    if definition is None:
        raise AppError(400, "detection.definition_required", "native rule definition is required")
    errors = validate_definition(definition)
    if errors:
        raise AppError(
            422,
            "detection.definition_invalid",
            "rule definition failed validation",
            details=[{"code": error} for error in errors],
        )
    if _definition_size(definition) > settings.detection_max_definition_bytes:
        raise AppError(400, "detection.definition_too_large", "rule definition exceeds the limit")
    provenance = {
        "origin": "operator_created",
        "source_attribution": str(actor_id) if actor_id else "local_operator",
        "fixture_data_class": "synthetic_fixture",
    }
    return definition, None, None, provenance, _validate_mitre(techniques)


async def _load_rule(session: AsyncSession, rule_id: uuid.UUID) -> DetectionRule:
    result = await session.execute(
        select(DetectionRule)
        .options(selectinload(DetectionRule.versions).selectinload(DetectionVersion.tests))
        .where(DetectionRule.id == rule_id)
    )
    rule = result.scalar_one_or_none()
    if rule is None:
        raise AppError(404, "rule_not_found", "detection rule was not found")
    return rule


async def validate_rule(payload: RuleValidationRequest) -> ValidationResponse:
    try:
        _prepare_material(
            source_type=payload.source_type,
            definition=payload.definition,
            sigma_source=payload.sigma_source,
            techniques=payload.mitre_techniques,
            actor_id=None,
        )
    except AppError as exc:
        errors = [str(item.get("code")) for item in exc.details or [{"code": exc.code}]]
        return ValidationResponse(valid=False, errors=errors)
    return ValidationResponse(valid=True, errors=[])


async def get_rule(session: AsyncSession, rule_id: uuid.UUID) -> DetectionRuleView:
    return _rule_view(await _load_rule(session, rule_id))


async def list_rules(session: AsyncSession) -> RuleListResponse:
    result = await session.execute(
        select(DetectionRule)
        .options(selectinload(DetectionRule.versions).selectinload(DetectionVersion.tests))
        .order_by(DetectionRule.key)
    )
    return RuleListResponse(items=[_rule_view(rule) for rule in result.scalars()])


async def create_rule(
    session: AsyncSession,
    payload: RuleCreateRequest,
    *,
    actor_id: uuid.UUID,
) -> DetectionRuleView:
    duplicate = await session.scalar(
        select(DetectionRule.id).where(DetectionRule.key == payload.key)
    )
    if duplicate is not None:
        raise AppError(409, "rule_key_exists", "rule key already exists")
    definition, sigma_source, sigma_hash, provenance, techniques = _prepare_material(
        source_type=payload.source_type,
        definition=payload.definition,
        sigma_source=payload.sigma_source,
        techniques=payload.mitre_techniques,
        actor_id=actor_id,
    )
    now = utc_now()
    rule = DetectionRule(
        key=payload.key,
        title=payload.title,
        description=payload.description,
        status="active" if payload.enabled else "draft",
    )
    version = DetectionVersion(
        rule=rule,
        version="1.0.0",
        severity=payload.severity,
        rationale=payload.rationale,
        false_positive_notes=payload.false_positive_notes,
        source_type=payload.source_type,
        definition=definition,
        sigma_source=sigma_source,
        sigma_sha256=sigma_hash,
        provenance=provenance,
        mitre_techniques=techniques,
        enabled=payload.enabled,
        published_at=now if payload.enabled else None,
    )
    session.add_all([rule, version])
    await session.flush()
    return _rule_view(await _load_rule(session, rule.id))


async def import_sigma_rule(
    session: AsyncSession,
    payload: SigmaImportRequest,
    *,
    actor_id: uuid.UUID,
) -> DetectionRuleView:
    validation = validate_sigma(payload.sigma_source)
    if not validation.valid:
        raise AppError(
            422,
            "detection.sigma_invalid",
            "sigma rule failed validation",
            details=[{"code": code} for code in validation.errors],
        )
    if not validation.mitre_techniques:
        raise AppError(
            400,
            "detection.mitre_required",
            "sigma rule must include a validated attack technique tag",
        )
    duplicate = await session.scalar(
        select(DetectionRule.id).where(DetectionRule.key == payload.key)
    )
    if duplicate is not None:
        raise AppError(409, "rule_key_exists", "rule key already exists")
    now = utc_now()
    rule = DetectionRule(
        key=payload.key,
        title=validation.title or payload.key,
        description=validation.description or "Imported Sigma-compatible detection rule.",
        status="active" if payload.enabled else "draft",
    )
    version = DetectionVersion(
        rule=rule,
        version="1.0.0",
        severity=validation.severity,
        rationale="Imported from a validated Sigma-compatible rule.",
        false_positive_notes="Review source false-positive guidance before enabling this rule.",
        source_type="sigma",
        definition=validation.definition,
        sigma_source=payload.sigma_source,
        sigma_sha256=validation.sha256,
        provenance=validation.provenance,
        mitre_techniques=[
            {"id": item["id"], "name": item["name"]} for item in validation.mitre_techniques
        ],
        enabled=payload.enabled,
        published_at=now if payload.enabled else None,
    )
    session.add_all([rule, version])
    await session.flush()
    return _rule_view(await _load_rule(session, rule.id))


async def create_version(
    session: AsyncSession,
    rule_id: uuid.UUID,
    payload: RuleVersionCreateRequest,
    *,
    actor_id: uuid.UUID,
) -> DetectionRuleView:
    rule = await _load_rule(session, rule_id)
    duplicate = await session.scalar(
        select(DetectionVersion.id).where(
            DetectionVersion.rule_id == rule_id,
            DetectionVersion.version == payload.version,
        )
    )
    if duplicate is not None:
        raise AppError(409, "rule_version_exists", "rule version already exists")
    definition, sigma_source, sigma_hash, provenance, techniques = _prepare_material(
        source_type=payload.source_type,
        definition=payload.definition,
        sigma_source=payload.sigma_source,
        techniques=payload.mitre_techniques,
        actor_id=actor_id,
    )
    now = utc_now()
    version = DetectionVersion(
        rule_id=rule_id,
        version=payload.version,
        severity=payload.severity,
        rationale=payload.rationale,
        false_positive_notes=payload.false_positive_notes,
        source_type=payload.source_type,
        definition=definition,
        sigma_source=sigma_source,
        sigma_sha256=sigma_hash,
        provenance=provenance,
        mitre_techniques=techniques,
        enabled=payload.enabled,
        published_at=now if payload.enabled else None,
    )
    if payload.enabled:
        for existing in rule.versions:
            existing.enabled = False
        rule.status = "active"
    session.add(version)
    await session.flush()
    return _rule_view(await _load_rule(session, rule_id))


async def update_rule(
    session: AsyncSession,
    rule_id: uuid.UUID,
    payload: RuleUpdateRequest,
) -> DetectionRuleView:
    rule = await _load_rule(session, rule_id)
    if payload.status == "active" and not any(version.enabled for version in rule.versions):
        raise AppError(
            400,
            "rule_no_enabled_version",
            "an active rule requires at least one enabled version",
        )
    rule.status = payload.status
    if payload.status in {"draft", "disabled"}:
        for version in rule.versions:
            version.enabled = False
    await session.flush()
    return _rule_view(await _load_rule(session, rule_id))


async def run_rule_tests(
    session: AsyncSession,
    rule_id: uuid.UUID,
) -> RuleTestRunResponse:
    rule = await _load_rule(session, rule_id)
    from app.detections import load_fixture_case

    results: list[RuleTestRunView] = []
    for version in rule.versions:
        for test in version.tests:
            try:
                events = load_fixture_case(test.fixture_name)
            except (KeyError, ValueError):
                results.append(
                    RuleTestRunView(
                        test_id=test.id,
                        name=test.name,
                        kind=cast(TestKind, test.kind),
                        passed=False,
                        result="not_evaluable",
                        reason="fixture_unavailable",
                        alert_count=0,
                    )
                )
                continue
            outcome = evaluate_definition(
                version.definition,
                events,
                detected_at=utc_now(),
            )
            expected = dict(test.expected)
            if "alert" in expected:
                passed = outcome.result == ("matched" if expected["alert"] else "no_match")
            elif expected.get("not_evaluable"):
                passed = outcome.result == "not_evaluable"
            elif expected.get("ignored"):
                passed = outcome.result != "matched"
            else:
                passed = False
            results.append(
                RuleTestRunView(
                    test_id=test.id,
                    name=test.name,
                    kind=cast(TestKind, test.kind),
                    passed=passed,
                    result=cast(DetectionResult, outcome.result),
                    reason=outcome.reason,
                    alert_count=len(outcome.matches),
                )
            )
    return RuleTestRunResponse(rule_id=rule_id, results=results)


def _event_dict(event: NormalizedEvent) -> dict[str, Any]:
    return {
        "id": str(event.id),
        "occurred_at": event.occurred_at.isoformat(),
        "provider": event.provider,
        "event_code": event.event_code,
        "action": event.action,
        "outcome": event.outcome,
        "identity_name": event.identity_name,
        "target_identity_name": event.target_identity_name,
        "asset_name": event.asset_name,
        "source_ip": str(event.source_ip) if event.source_ip is not None else None,
        "session_ref": event.session_ref,
        "mitre_technique": event.mitre_technique,
        "attributes": dict(event.attributes),
        "data_class": event.data_class,
    }


def _evidence_summary(event: NormalizedEvent) -> dict[str, Any]:
    return {
        "id": str(event.id),
        "occurred_at": event.occurred_at.isoformat(),
        "provider": event.provider,
        "event_code": event.event_code,
        "action": event.action,
        "outcome": event.outcome,
        "identity_name": event.identity_name,
        "target_identity_name": event.target_identity_name,
        "asset_name": event.asset_name,
        "source_ip": str(event.source_ip) if event.source_ip is not None else None,
        "data_class": event.data_class,
    }


async def replay(
    session: AsyncSession,
    payload: ReplayRequest,
    *,
    actor_id: uuid.UUID,
    actor_ip: str | None,
) -> ReplayResponse:
    await enforce_detection_rate_limit(str(actor_id), "replay")
    detected_at = utc_now()
    end = payload.end or detected_at
    start = payload.start or end - timedelta(hours=24)
    if start.tzinfo is None:
        start = start.replace(tzinfo=UTC)
    if end.tzinfo is None:
        end = end.replace(tzinfo=UTC)
    if start >= end:
        raise AppError(400, "detection.invalid_range", "start must be before end")
    max_range = timedelta(hours=settings.detection_max_replay_hours)
    if end - start > max_range:
        raise AppError(
            400, "detection.range_too_large", "replay range exceeds the configured limit"
        )
    limit = payload.limit or settings.detection_max_replay_events
    if limit > settings.detection_max_replay_events:
        raise AppError(
            400, "detection.limit_too_large", "replay event limit exceeds the configured limit"
        )

    event_result = await session.execute(
        select(NormalizedEvent)
        .where(NormalizedEvent.occurred_at >= start, NormalizedEvent.occurred_at <= end)
        .order_by(NormalizedEvent.occurred_at, NormalizedEvent.id)
        .limit(limit + 1)
    )
    events = list(event_result.scalars())
    if len(events) > limit:
        raise AppError(
            400, "detection.too_many_events", "replay event count exceeds the configured limit"
        )
    event_map = {str(event.id): event for event in events}
    event_dicts = [_event_dict(event) for event in events]

    rule_query = (
        select(DetectionVersion, DetectionRule)
        .join(DetectionRule, DetectionRule.id == DetectionVersion.rule_id)
        .where(
            DetectionVersion.enabled.is_(True),
            DetectionRule.status == "active",
        )
    )
    if payload.rule_id is not None:
        rule_query = rule_query.where(DetectionRule.id == payload.rule_id)
    if payload.version is not None:
        rule_query = rule_query.where(DetectionVersion.version == payload.version)
    rule_result = await session.execute(
        rule_query.order_by(DetectionRule.key, DetectionVersion.version).limit(
            settings.detection_max_replay_rules + 1
        )
    )
    rule_rows = list(rule_result.all())
    if len(rule_rows) > settings.detection_max_replay_rules:
        raise AppError(
            400, "detection.too_many_rules", "replay rule count exceeds the configured limit"
        )

    replay_id = uuid.uuid4().hex[:32]
    results: list[ReplayRuleResult] = []
    total_created = 0
    total_suppressed = 0

    for version, rule in rule_rows:
        outcome = evaluate_definition(version.definition, event_dicts, detected_at=detected_at)
        created = 0
        suppressed = 0
        for match in outcome.matches:
            dedupe = build_dedupe_key(rule.key, version.version, version.definition, match)
            grouping = build_group_key(rule.key, version.version, version.definition, match)
            existing = await session.scalar(
                select(Alert.id).where(Alert.dedupe_key == dedupe).limit(1)
            )
            if existing is not None:
                suppressed += 1
                continue
            suppression_seconds = int(version.definition.get("suppression_seconds", 0) or 0)
            if suppression_seconds > 0:
                cutoff = detected_at - timedelta(seconds=suppression_seconds)
                recent = await session.scalar(
                    select(Alert.id)
                    .where(
                        Alert.detection_version_id == version.id,
                        Alert.group_key == grouping,
                        Alert.created_at >= cutoff,
                    )
                    .limit(1)
                )
                if recent is not None:
                    suppressed += 1
                    continue
            evidence_events = [event_map[identifier] for identifier in match.evidence_ids]
            first = evidence_events[0]
            alert = Alert(
                rule_id=rule.id,
                detection_version_id=version.id,
                dedupe_key=dedupe,
                group_key=grouping,
                severity=version.severity,
                status="new",
                title=f"{rule.title} detected",
                description=(
                    f"{rule.key} version {version.version} matched "
                    f"{len(evidence_events)} stored normalized event(s)."
                ),
                identity_name=first.identity_name,
                target_identity_name=first.target_identity_name,
                asset_name=first.asset_name,
                source_ip=str(first.source_ip) if first.source_ip is not None else None,
                occurred_at=match.window_start,
                detected_at=detected_at,
                mitre_techniques=version.mitre_techniques,
                detail={
                    "rule_key": rule.key,
                    "rule_version": version.version,
                    "source_type": version.source_type,
                    "correlation_values": match.correlation_values,
                    "summary": match.summary,
                    "dedupe_key": dedupe,
                    "group_key": grouping,
                    "window_seconds": version.definition["window_seconds"],
                },
            )
            session.add(alert)
            await session.flush()
            for evidence_event in evidence_events:
                session.add(
                    AlertEvidence(
                        alert_id=alert.id,
                        normalized_event_id=evidence_event.id,
                        role="match",
                        summary=_evidence_summary(evidence_event),
                    )
                )
            created += 1
        await write_audit(
            session,
            action="detection.replay.rule",
            actor_user_id=actor_id,
            source_ip=actor_ip,
            target_type="detection_version",
            target_id=version.id,
            context={
                "replay_id": replay_id,
                "rule_key": rule.key,
                "version": version.version,
                "alerts_created": created,
                "alerts_suppressed": suppressed,
            },
        )
        evaluation_result = (
            "matched"
            if outcome.result == "matched" and created > 0
            else "suppressed"
            if outcome.result == "matched"
            else outcome.result
        )
        session.add(
            DetectionEvaluation(
                rule_version_id=version.id,
                replay_id=replay_id,
                result=evaluation_result,
                event_count=outcome.event_count,
                match_count=len(outcome.matches),
                evidence_count=outcome.evidence_count,
                reason=outcome.reason,
                window_start=start,
                window_end=end,
                detail={
                    "rule_key": rule.key,
                    "rule_version": version.version,
                    "alerts_created": created,
                    "alerts_suppressed": suppressed,
                    "definition_schema": version.definition.get("schema_version"),
                },
            )
        )
        total_created += created
        total_suppressed += suppressed
        results.append(
            ReplayRuleResult(
                rule_key=rule.key,
                version=version.version,
                result=cast(DetectionResult, evaluation_result),
                reason=outcome.reason,
                event_count=outcome.event_count,
                match_count=len(outcome.matches),
                evidence_count=outcome.evidence_count,
                alerts_created=created,
                alerts_suppressed=suppressed,
            )
        )
    await session.flush()
    return ReplayResponse(
        replay_id=replay_id,
        start=start,
        end=end,
        events_evaluated=len(events),
        rules_evaluated=len(rule_rows),
        alerts_created=total_created,
        alerts_suppressed=total_suppressed,
        results=results,
    )


async def coverage(session: AsyncSession) -> CoverageResponse:
    from app.services.workbench import build_coverage_details

    categories, coverage_rules = await build_coverage_details(session)
    rules = list(
        (
            await session.execute(
                select(DetectionRule).options(
                    selectinload(DetectionRule.versions).selectinload(DetectionVersion.tests)
                )
            )
        ).scalars()
    )
    enabled_versions = sum(
        1
        for rule in rules
        for version in rule.versions
        if version.enabled and rule.status == "active"
    )
    rule_tests = sum(len(version.tests) for rule in rules for version in rule.versions)
    mapped = 0
    by_severity: dict[str, int] = {}
    techniques: dict[str, str] = {}
    for rule in rules:
        rule_techniques = {
            item["id"]: item["name"]
            for version in rule.versions
            for item in version.mitre_techniques
        }
        if rule_techniques:
            mapped += 1
        techniques.update(rule_techniques)
        for version in rule.versions:
            by_severity[version.severity] = by_severity.get(version.severity, 0) + 1
    return CoverageResponse(
        rules=len(rules),
        active_rules=sum(1 for rule in rules if rule.status == "active"),
        enabled_versions=enabled_versions,
        rule_tests=rule_tests,
        mapped_rules=mapped,
        unmapped_rules=len(rules) - mapped,
        by_severity=dict(sorted(by_severity.items())),
        techniques=[
            MitreTechniqueView(id=identifier, name=name)
            for identifier, name in sorted(techniques.items())
        ],
        categories=categories,
        coverage_rules=coverage_rules,
        limitations=[
            *_LIMITATIONS,
            "Coverage categories are derived from committed fixtures and telemetry health.",
        ],
    )


def _evidence_view(evidence: AlertEvidence) -> AlertEvidenceView:
    event = evidence.event
    return AlertEvidenceView(
        id=evidence.id,
        normalized_event_id=evidence.normalized_event_id,
        role=evidence.role,
        summary=dict(evidence.summary),
        event=EvidenceEventView(
            id=event.id,
            occurred_at=event.occurred_at,
            provider=event.provider,
            event_code=event.event_code,
            action=event.action,
            outcome=cast(Literal["success", "failure", "unknown"], event.outcome),
            identity_name=event.identity_name,
            target_identity_name=event.target_identity_name,
            asset_name=event.asset_name,
            source_ip=str(event.source_ip) if event.source_ip is not None else None,
            attributes=dict(event.attributes),
        ),
    )


async def alert_view(session: AsyncSession, alert_id: uuid.UUID) -> AlertView:
    result = await session.execute(
        select(Alert)
        .options(
            selectinload(Alert.evidence).selectinload(AlertEvidence.event),
            selectinload(Alert.notes),
            selectinload(Alert.feedback),
        )
        .where(Alert.id == alert_id)
    )
    alert = result.scalar_one_or_none()
    if alert is None:
        raise AppError(404, "alert_not_found", "alert was not found")
    rule_key, rule_version = (
        await session.execute(
            select(DetectionRule.key, DetectionVersion.version)
            .join(DetectionVersion, DetectionVersion.rule_id == DetectionRule.id)
            .where(
                DetectionRule.id == alert.rule_id,
                DetectionVersion.id == alert.detection_version_id,
            )
        )
    ).one()
    view_data = {
        name: getattr(alert, name)
        for name in AlertView.model_fields
        if name not in {"rule_key", "rule_version"}
    }
    view_data["rule_key"] = rule_key
    view_data["rule_version"] = rule_version
    view_data["evidence"] = [_evidence_view(item) for item in alert.evidence]
    return AlertView.model_validate(view_data)


def _cursor(status: str | None, created_at: datetime, identifier: uuid.UUID) -> str:
    raw = json.dumps(
        {"status": status, "created_at": created_at.isoformat(), "id": str(identifier)},
        sort_keys=True,
        separators=(",", ":"),
    )
    return base64.urlsafe_b64encode(raw.encode("utf-8")).decode("ascii").rstrip("=")


def _decode_cursor(cursor: str) -> tuple[str | None, datetime, uuid.UUID]:
    padded = cursor + "=" * (-len(cursor) % 4)
    try:
        raw = cast(dict[str, Any], json.loads(base64.urlsafe_b64decode(padded.encode("ascii"))))
        raw_status = raw.get("status")
        status = str(raw_status) if isinstance(raw_status, str) else None
        created_at = datetime.fromisoformat(str(raw["created_at"]))
        identifier = uuid.UUID(str(raw["id"]))
    except (KeyError, ValueError, TypeError) as exc:
        raise AppError(400, "detection.invalid_cursor", "invalid alert cursor") from exc
    return status, created_at, identifier


async def list_alerts(
    session: AsyncSession,
    *,
    limit: int,
    cursor: str | None,
    status: str | None,
    severity: str | None,
    rule_key: str | None,
    identity_name: str | None,
    asset_name: str | None,
) -> Any:
    from app.schemas.detections import AlertListResponse

    query = (
        select(Alert)
        .options(
            selectinload(Alert.evidence).selectinload(AlertEvidence.event),
            selectinload(Alert.notes),
            selectinload(Alert.feedback),
        )
        .order_by(Alert.created_at.desc(), Alert.id.desc())
    )
    if status is not None:
        query = query.where(Alert.status == status)
    if severity is not None:
        query = query.where(Alert.severity == severity)
    if identity_name is not None:
        query = query.where(Alert.identity_name.ilike(f"%{identity_name}%"))
    if asset_name is not None:
        query = query.where(Alert.asset_name.ilike(f"%{asset_name}%"))
    if rule_key is not None:
        query = query.join(DetectionRule, DetectionRule.id == Alert.rule_id).where(
            DetectionRule.key == rule_key
        )
    if cursor is not None:
        cursor_status, cursor_at, cursor_id = _decode_cursor(cursor)
        if cursor_status != status:
            raise AppError(400, "detection.invalid_cursor", "cursor does not match current filters")
        from sqlalchemy import and_, or_

        query = query.where(
            or_(
                Alert.created_at < cursor_at,
                and_(Alert.created_at == cursor_at, Alert.id < cursor_id),
            )
        )
    rows = list((await session.execute(query.limit(limit + 1))).scalars())
    items = [await alert_view(session, alert.id) for alert in rows[:limit]]
    next_cursor = None
    if len(rows) > limit and items:
        last = rows[limit - 1]
        next_cursor = _cursor(status, last.created_at, last.id)
    return AlertListResponse(items=items, next_cursor=next_cursor)


async def update_alert(
    session: AsyncSession,
    alert_id: uuid.UUID,
    *,
    status: str | None,
    assigned_to: str | None,
    assignment_provided: bool,
    actor_id: uuid.UUID,
    actor_ip: str | None,
) -> AlertView:
    result = await session.execute(select(Alert).where(Alert.id == alert_id))
    alert = result.scalar_one_or_none()
    if alert is None:
        raise AppError(404, "alert_not_found", "alert was not found")
    if status is not None:
        alert.status = status
    if assignment_provided:
        alert.assigned_to = assigned_to
    await write_audit(
        session,
        action="alert.updated",
        actor_user_id=actor_id,
        source_ip=actor_ip,
        target_type="alert",
        target_id=alert.id,
        context={"status": alert.status, "assigned_to": alert.assigned_to},
    )
    await session.flush()
    return await alert_view(session, alert_id)


async def add_feedback(
    session: AsyncSession,
    alert_id: uuid.UUID,
    *,
    label: str,
    reason: str | None,
    actor_id: uuid.UUID,
    actor_ip: str | None,
) -> AlertView:
    from app.models import AlertFeedback

    alert = await session.scalar(select(Alert).where(Alert.id == alert_id))
    if alert is None:
        raise AppError(404, "alert_not_found", "alert was not found")
    session.add(AlertFeedback(alert_id=alert_id, analyst_id=actor_id, label=label, reason=reason))
    await write_audit(
        session,
        action="alert.feedback",
        actor_user_id=actor_id,
        source_ip=actor_ip,
        target_type="alert",
        target_id=alert_id,
        context={"label": label},
    )
    await session.flush()
    return await alert_view(session, alert_id)


async def add_note(
    session: AsyncSession,
    alert_id: uuid.UUID,
    *,
    note: str,
    actor_id: uuid.UUID,
    actor_ip: str | None,
) -> AlertView:
    from app.models import AlertNote

    alert = await session.scalar(select(Alert).where(Alert.id == alert_id))
    if alert is None:
        raise AppError(404, "alert_not_found", "alert was not found")
    session.add(AlertNote(alert_id=alert_id, author_id=actor_id, note=note))
    await write_audit(
        session,
        action="alert.note_added",
        actor_user_id=actor_id,
        source_ip=actor_ip,
        target_type="alert",
        target_id=alert_id,
        context={"note_length": len(note)},
    )
    await session.flush()
    return await alert_view(session, alert_id)
