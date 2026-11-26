from __future__ import annotations

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Request
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import Principal, client_ip, require_permission
from app.core.db import get_session
from app.core.permissions import PermissionName
from app.schemas.detections import (
    DetectionRuleView,
    ReplayRequest,
    ReplayResponse,
    RuleCreateRequest,
    RuleListResponse,
    RuleTestRunResponse,
    RuleUpdateRequest,
    RuleValidationRequest,
    RuleVersionCreateRequest,
    SigmaImportRequest,
    ValidationResponse,
)
from app.services.audit import write_audit
from app.services.detections import (
    create_rule,
    create_version,
    get_rule,
    import_sigma_rule,
    list_rules,
    replay,
    run_rule_tests,
    update_rule,
    validate_rule,
)

router = APIRouter(prefix="/rules", tags=["detections"])


@router.get("", response_model=RuleListResponse)
async def list_rules_route(
    _principal: Annotated[Principal, Depends(require_permission(PermissionName.RULES_READ.value))],
    session: Annotated[AsyncSession, Depends(get_session)],
) -> RuleListResponse:
    return await list_rules(session)


@router.post("/validate", response_model=ValidationResponse)
async def validate_rule_route(
    _payload: RuleValidationRequest,
    _principal: Annotated[Principal, Depends(require_permission(PermissionName.RULES_WRITE.value))],
) -> ValidationResponse:
    return await validate_rule(_payload)


@router.post("/import-sigma", response_model=DetectionRuleView, status_code=201)
async def import_sigma_route(
    payload: SigmaImportRequest,
    request: Request,
    principal: Annotated[Principal, Depends(require_permission(PermissionName.RULES_WRITE.value))],
    session: Annotated[AsyncSession, Depends(get_session)],
) -> DetectionRuleView:
    view = await import_sigma_rule(session, payload, actor_id=principal.user.id)
    await write_audit(
        session,
        action="detection_rule.sigma_imported",
        actor_user_id=principal.user.id,
        source_ip=client_ip(request),
        target_type="detection_rule",
        target_id=view.id,
        context={"key": view.key, "enabled": payload.enabled},
    )
    await session.commit()
    return view


@router.post("", response_model=DetectionRuleView, status_code=201)
async def create_rule_route(
    payload: RuleCreateRequest,
    request: Request,
    principal: Annotated[Principal, Depends(require_permission(PermissionName.RULES_WRITE.value))],
    session: Annotated[AsyncSession, Depends(get_session)],
) -> DetectionRuleView:
    view = await create_rule(session, payload, actor_id=principal.user.id)
    await write_audit(
        session,
        action="detection_rule.created",
        actor_user_id=principal.user.id,
        source_ip=client_ip(request),
        target_type="detection_rule",
        target_id=view.id,
        context={"key": view.key, "source_type": payload.source_type, "enabled": payload.enabled},
    )
    await session.commit()
    return view


@router.get("/{rule_id}", response_model=DetectionRuleView)
async def get_rule_route(
    rule_id: uuid.UUID,
    _principal: Annotated[Principal, Depends(require_permission(PermissionName.RULES_READ.value))],
    session: Annotated[AsyncSession, Depends(get_session)],
) -> DetectionRuleView:
    return await get_rule(session, rule_id)


@router.post("/{rule_id}/versions", response_model=DetectionRuleView, status_code=201)
async def create_version_route(
    rule_id: uuid.UUID,
    payload: RuleVersionCreateRequest,
    request: Request,
    principal: Annotated[Principal, Depends(require_permission(PermissionName.RULES_WRITE.value))],
    session: Annotated[AsyncSession, Depends(get_session)],
) -> DetectionRuleView:
    view = await create_version(session, rule_id, payload, actor_id=principal.user.id)
    await write_audit(
        session,
        action="detection_rule.version_created",
        actor_user_id=principal.user.id,
        source_ip=client_ip(request),
        target_type="detection_rule",
        target_id=rule_id,
        context={"version": payload.version, "enabled": payload.enabled},
    )
    await session.commit()
    return view


@router.patch("/{rule_id}", response_model=DetectionRuleView)
async def update_rule_route(
    rule_id: uuid.UUID,
    payload: RuleUpdateRequest,
    request: Request,
    principal: Annotated[Principal, Depends(require_permission(PermissionName.RULES_WRITE.value))],
    session: Annotated[AsyncSession, Depends(get_session)],
) -> DetectionRuleView:
    view = await update_rule(session, rule_id, payload)
    await write_audit(
        session,
        action="detection_rule.status_changed",
        actor_user_id=principal.user.id,
        source_ip=client_ip(request),
        target_type="detection_rule",
        target_id=rule_id,
        context={"status": payload.status},
    )
    await session.commit()
    return view


@router.get("/{rule_id}/tests", response_model=RuleTestRunResponse)
async def list_rule_tests_route(
    rule_id: uuid.UUID,
    _principal: Annotated[Principal, Depends(require_permission(PermissionName.RULES_READ.value))],
    session: Annotated[AsyncSession, Depends(get_session)],
) -> RuleTestRunResponse:
    return await run_rule_tests(session, rule_id)


@router.post("/{rule_id}/tests/run", response_model=RuleTestRunResponse)
async def run_rule_tests_route(
    rule_id: uuid.UUID,
    request: Request,
    principal: Annotated[Principal, Depends(require_permission(PermissionName.RULES_WRITE.value))],
    session: Annotated[AsyncSession, Depends(get_session)],
) -> RuleTestRunResponse:
    result = await run_rule_tests(session, rule_id)
    await write_audit(
        session,
        action="detection_rule.tests_run",
        actor_user_id=principal.user.id,
        source_ip=client_ip(request),
        target_type="detection_rule",
        target_id=rule_id,
        context={"passed": sum(1 for item in result.results if item.passed)},
    )
    await session.commit()
    return result


@router.post("/{rule_id}/replay", response_model=ReplayResponse)
async def replay_rule_route(
    rule_id: uuid.UUID,
    payload: ReplayRequest,
    request: Request,
    principal: Annotated[Principal, Depends(require_permission(PermissionName.RULES_REPLAY.value))],
    session: Annotated[AsyncSession, Depends(get_session)],
) -> ReplayResponse:
    request_payload = payload.model_copy(update={"rule_id": rule_id})
    result = await replay(
        session,
        request_payload,
        actor_id=principal.user.id,
        actor_ip=client_ip(request),
    )
    await write_audit(
        session,
        action="detection.replay",
        actor_user_id=principal.user.id,
        source_ip=client_ip(request),
        target_type="detection_rule",
        target_id=rule_id,
        context={
            "replay_id": result.replay_id,
            "events_evaluated": result.events_evaluated,
            "alerts_created": result.alerts_created,
        },
    )
    await session.commit()
    return result
