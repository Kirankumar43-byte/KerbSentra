from __future__ import annotations

import uuid
from datetime import timedelta
from typing import Any, cast

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.authorization import (
    NOT_FOUND,
    authorize_object,
    record_authorization_audit,
)
from app.core.config import get_settings
from app.core.errors import AppError
from app.core.time import utc_now
from app.models import Playbook, ResponseApproval, ResponseExecution
from app.schemas.response import (
    ApprovalStatus,
    ApprovalTargetType,
    ExecutionStatus,
    PlaybookActionType,
    PlaybookListResponse,
    PlaybookMode,
    PlaybookView,
    ResponseApprovalView,
    ResponseDecisionRequest,
    ResponseExecutionView,
    ResponseMode,
    ResponseRequestCreate,
    ResponseRequestListResponse,
)
from app.services.audit import write_audit
from app.services.incidents import get_incident_row

settings = get_settings()

LIMITATIONS = [
    "Response playbooks are simulation-only and do not change endpoints, "
    "accounts, or network controls.",
    "Approval records are single-use, expire after a configured TTL, and require a second person.",
    "AI output cannot initiate a response request or execution.",
]

_COMPATIBLE_TARGETS: dict[PlaybookActionType, frozenset[ApprovalTargetType]] = {
    "disable_account": frozenset({"identity"}),
    "lock_account": frozenset({"identity"}),
    "block_ip": frozenset({"ip_address"}),
    "revoke_sessions": frozenset({"identity", "session"}),
}


def _playbook_view(row: Playbook) -> PlaybookView:
    return PlaybookView(
        id=row.id,
        key=row.key,
        title=row.title,
        description=row.description,
        mode=cast(PlaybookMode, row.mode),
        action_type=cast(PlaybookActionType, row.action_type),
        enabled=row.enabled,
        created_at=row.created_at,
        updated_at=row.updated_at,
    )


def _approval_view(row: ResponseApproval) -> ResponseApprovalView:
    return ResponseApprovalView(
        id=row.id,
        incident_id=row.incident_id,
        playbook_id=row.playbook_id,
        requested_by=row.requested_by,
        approved_by=row.approved_by,
        target_type=cast(ApprovalTargetType, row.target_type),
        target_identifier=row.target_identifier,
        environment_name=row.environment_name,
        status=cast(ApprovalStatus, row.status),
        reason=row.reason,
        decided_at=row.decided_at,
        expires_at=row.expires_at,
        consumed_at=row.consumed_at,
        created_at=row.created_at,
        limitations=list(LIMITATIONS),
    )


def _execution_view(row: ResponseExecution) -> ResponseExecutionView:
    return ResponseExecutionView(
        id=row.id,
        approval_id=row.approval_id,
        incident_id=row.incident_id,
        playbook_id=row.playbook_id,
        mode=cast(ResponseMode, row.mode),
        status=cast(ExecutionStatus, row.status),
        started_at=row.started_at,
        finished_at=row.finished_at,
        result=row.result,
        rollback_detail=row.rollback_detail,
        actor_user_id=row.actor_user_id,
        created_at=row.created_at,
        limitations=list(LIMITATIONS),
    )


async def list_playbooks(session: AsyncSession) -> PlaybookListResponse:
    result = await session.execute(
        select(Playbook)
        .where(Playbook.enabled.is_(True), Playbook.mode == "simulation")
        .order_by(Playbook.key)
    )
    return PlaybookListResponse(
        items=[_playbook_view(row) for row in result.scalars().all()],
        limitations=list(LIMITATIONS),
    )


async def create_response_request(
    session: AsyncSession,
    *,
    payload: ResponseRequestCreate,
    actor_id: uuid.UUID,
    actor_ip: str | None,
) -> ResponseApprovalView:
    if settings.response_mode != "simulation":
        raise AppError(409, "response.mode_unavailable", "response mode is unavailable")
    incident = await get_incident_row(session, payload.incident_id)
    playbook = await session.get(Playbook, payload.playbook_id)
    if playbook is None or not playbook.enabled or playbook.mode != "simulation":
        raise AppError(409, "response.playbook_unavailable", "playbook is unavailable")
    action_type = cast(PlaybookActionType, playbook.action_type)
    if payload.target_type not in _COMPATIBLE_TARGETS[action_type]:
        raise AppError(
            400,
            "response.target_type_mismatch",
            "target type is not compatible with the playbook",
        )
    if payload.environment_name not in settings.response_environment_list:
        raise AppError(400, "response.environment_not_allowed", "environment is not allowed")
    approval = ResponseApproval(
        incident_id=incident.id,
        playbook_id=playbook.id,
        requested_by=actor_id,
        target_type=payload.target_type,
        target_identifier=payload.target_identifier.strip(),
        environment_name=payload.environment_name,
        status="pending",
        reason=payload.reason.strip(),
        expires_at=utc_now() + timedelta(seconds=settings.response_approval_ttl_seconds),
    )
    session.add(approval)
    await write_audit(
        session,
        action="response.requested",
        actor_user_id=actor_id,
        target_type="response_approval",
        target_id=approval.id,
        source_ip=actor_ip,
        context={
            "incident_id": str(incident.id),
            "playbook_id": str(playbook.id),
            "mode": "simulation",
            "target_type": payload.target_type,
        },
    )
    await session.flush()
    view = _approval_view(approval)
    await session.commit()
    return view


async def list_response_requests(
    session: AsyncSession,
    *,
    incident_id: uuid.UUID | None,
    limit: int,
    cursor: str | None,
) -> ResponseRequestListResponse:
    offset = 0
    if cursor is not None:
        try:
            offset = int(cursor)
        except ValueError as exc:
            raise AppError(400, "response.invalid_cursor", "invalid cursor") from exc
        if offset < 0:
            raise AppError(400, "response.invalid_cursor", "invalid cursor")
    query = select(ResponseApproval).order_by(
        ResponseApproval.created_at.desc(), ResponseApproval.id.desc()
    )
    if incident_id is not None:
        query = query.where(ResponseApproval.incident_id == incident_id)
    result = await session.execute(query.limit(limit + 1).offset(offset))
    rows = result.scalars().all()
    items = [_approval_view(row) for row in rows[:limit]]
    next_cursor = str(offset + limit) if len(rows) > limit else None
    return ResponseRequestListResponse(
        items=items, next_cursor=next_cursor, limitations=list(LIMITATIONS)
    )


async def _locked_approval(
    session: AsyncSession, approval_id: uuid.UUID
) -> ResponseApproval | None:
    result = await session.execute(
        select(ResponseApproval).where(ResponseApproval.id == approval_id).with_for_update()
    )
    return result.scalar_one_or_none()


async def _authorize_approval(
    session: AsyncSession,
    *,
    approval_id: uuid.UUID,
    principal: Any | None,
    permission: str,
    actor_ip: str | None,
    path: str | None,
) -> ResponseApproval:
    async def load() -> ResponseApproval | None:
        return await _locked_approval(session, approval_id)

    if principal is None:
        approval = await load()
        if approval is None:
            raise AppError(404, NOT_FOUND, "response approval not found")
        return approval
    return await authorize_object(
        session,
        actor=principal,
        permission=permission,
        resource_type="response_approval",
        resource_id=approval_id,
        load=load,
        source_ip=actor_ip,
        path=path,
    )


async def get_response_request(
    session: AsyncSession, approval_id: uuid.UUID
) -> ResponseApprovalView:
    approval = await session.get(ResponseApproval, approval_id)
    if approval is None:
        raise AppError(404, "response.approval_not_found", "response approval not found")
    return _approval_view(approval)


async def decide_response_request(
    session: AsyncSession,
    *,
    approval_id: uuid.UUID,
    payload: ResponseDecisionRequest,
    actor_id: uuid.UUID,
    actor_ip: str | None,
    principal: Any | None = None,
    path: str | None = None,
) -> ResponseApprovalView:
    approval = await _authorize_approval(
        session,
        approval_id=approval_id,
        principal=principal,
        permission="response.approve",
        actor_ip=actor_ip,
        path=path,
    )
    now = utc_now()
    if approval.status == "pending" and approval.expires_at <= now:
        approval.status = "expired"
        approval.decided_at = now
        await write_audit(
            session,
            action="response.expired",
            actor_user_id=actor_id,
            target_type="response_approval",
            target_id=approval.id,
            source_ip=actor_ip,
            context={"expires_at": approval.expires_at.isoformat()},
        )
        await session.commit()
        raise AppError(409, "response.expired", "response approval has expired")
    if approval.status != "pending":
        raise AppError(409, "response.not_pending", "response approval is not pending")
    if approval.requested_by is not None and approval.requested_by == actor_id:
        await write_audit(
            session,
            action="response.self_approval_rejected",
            actor_user_id=actor_id,
            target_type="response_approval",
            target_id=approval.id,
            source_ip=actor_ip,
            context={"reason": "second person required"},
        )
        await session.commit()
        raise AppError(403, "response.self_approval", "self-approval is not permitted")
    approval.approved_by = actor_id
    approval.decided_at = now
    approval.status = "approved" if payload.decision == "approve" else "rejected"
    await write_audit(
        session,
        action=f"response.{approval.status}",
        actor_user_id=actor_id,
        target_type="response_approval",
        target_id=approval.id,
        source_ip=actor_ip,
        context={"decision": payload.decision, "note": payload.note},
    )
    view = _approval_view(approval)
    await session.commit()
    return view


async def execute_response(
    session: AsyncSession,
    *,
    approval_id: uuid.UUID,
    actor_id: uuid.UUID,
    actor_ip: str | None,
    principal: Any | None = None,
    path: str | None = None,
) -> ResponseExecutionView:
    approval = await _authorize_approval(
        session,
        approval_id=approval_id,
        principal=principal,
        permission="response.execute",
        actor_ip=actor_ip,
        path=path,
    )
    now = utc_now()
    if approval.status == "approved" and approval.expires_at <= now:
        approval.status = "expired"
        approval.decided_at = now
        await write_audit(
            session,
            action="response.expired",
            actor_user_id=actor_id,
            target_type="response_approval",
            target_id=approval.id,
            source_ip=actor_ip,
            context={"expires_at": approval.expires_at.isoformat()},
        )
        await session.commit()
        raise AppError(409, "response.expired", "response approval has expired")
    existing = await session.execute(
        select(ResponseExecution).where(ResponseExecution.approval_id == approval.id)
    )
    if existing.scalars().first() is not None:
        await write_audit(
            session,
            action="response.replay_rejected",
            actor_user_id=actor_id,
            target_type="response_approval",
            target_id=approval.id,
            source_ip=actor_ip,
            context={"reason": "approval already consumed"},
        )
        await session.commit()
        raise AppError(409, "response.already_executed", "approval was already executed")
    if approval.status != "approved":
        raise AppError(409, "response.not_approved", "response approval is not approved")
    if approval.requested_by is not None and approval.requested_by == actor_id:
        await write_audit(
            session,
            action="response.self_execution_rejected",
            actor_user_id=actor_id,
            target_type="response_approval",
            target_id=approval.id,
            source_ip=actor_ip,
            context={"reason": "second person required"},
        )
        await session.commit()
        raise AppError(403, "response.self_approval", "the requester cannot execute this response")
    if approval.approved_by is not None and approval.approved_by == actor_id:
        await write_audit(
            session,
            action="response.same_executor_rejected",
            actor_user_id=actor_id,
            target_type="response_approval",
            target_id=approval.id,
            source_ip=actor_ip,
            context={"reason": "execution requires a separate operator"},
        )
        await session.commit()
        raise AppError(403, "response.self_execution", "the approver cannot execute this response")
    playbook = await session.get(Playbook, approval.playbook_id)
    if playbook is None or playbook.mode != "simulation" or not playbook.enabled:
        raise AppError(409, "response.playbook_unavailable", "playbook is unavailable")
    if settings.response_mode != "simulation":
        raise AppError(409, "response.mode_unavailable", "response mode is unavailable")
    if approval.environment_name not in settings.response_environment_list:
        raise AppError(400, "response.environment_not_allowed", "environment is not allowed")
    result: dict[str, Any] = {
        "mode": "simulation",
        "action_type": playbook.action_type,
        "target_type": approval.target_type,
        "target_identifier": approval.target_identifier,
        "environment_name": approval.environment_name,
        "changed_external_state": False,
        "message": "Simulated response recorded; no external change was made.",
    }
    execution = ResponseExecution(
        approval_id=approval.id,
        incident_id=approval.incident_id,
        playbook_id=playbook.id,
        mode="simulation",
        status="succeeded",
        finished_at=now,
        result=result,
        rollback_detail={"required": False, "reason": "simulation-only"},
        actor_user_id=actor_id,
    )
    try:
        session.add(execution)
        approval.status = "consumed"
        approval.consumed_at = now
        await write_audit(
            session,
            action="response.executed_simulation",
            actor_user_id=actor_id,
            target_type="response_execution",
            target_id=execution.id,
            source_ip=actor_ip,
            context={
                "approval_id": str(approval.id),
                "incident_id": str(approval.incident_id),
                "playbook_id": str(playbook.id),
                "mode": "simulation",
            },
        )
        await session.flush()
        view = _execution_view(execution)
        await session.commit()
    except IntegrityError as exc:
        await session.rollback()
        await record_authorization_audit(
            session,
            action="response.conflict",
            actor_user_id=actor_id,
            source_ip=actor_ip,
            context={
                "resource_type": "response_approval",
                "resource_id": approval_id,
                "path": path or "unknown",
                "reason": "concurrent_execution",
            },
        )
        raise AppError(409, "response.conflict", "response execution conflict") from exc
    return view


async def get_response_execution(
    session: AsyncSession, execution_id: uuid.UUID
) -> ResponseExecutionView:
    execution = await session.get(ResponseExecution, execution_id)
    if execution is None:
        raise AppError(404, "response.execution_not_found", "response execution not found")
    return _execution_view(execution)
