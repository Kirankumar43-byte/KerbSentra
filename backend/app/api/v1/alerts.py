from __future__ import annotations

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Query, Request
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import Principal, client_ip, require_permission
from app.core.db import get_session
from app.core.permissions import PermissionName
from app.schemas.detections import (
    AlertFeedbackRequest,
    AlertListResponse,
    AlertNoteRequest,
    AlertNoteView,
    AlertUpdateRequest,
    AlertView,
)
from app.services.detections import add_feedback, add_note, alert_view, list_alerts, update_alert

router = APIRouter(prefix="/alerts", tags=["alerts"])


@router.get("", response_model=AlertListResponse)
async def list_alerts_route(
    _principal: Annotated[Principal, Depends(require_permission(PermissionName.ALERTS_READ.value))],
    session: Annotated[AsyncSession, Depends(get_session)],
    limit: Annotated[int, Query(ge=1, le=200)] = 50,
    cursor: str | None = None,
    status: Annotated[str | None, Query(max_length=20)] = None,
    severity: Annotated[str | None, Query(max_length=20)] = None,
    rule_key: Annotated[str | None, Query(max_length=80)] = None,
    identity_name: Annotated[str | None, Query(max_length=256)] = None,
    asset_name: Annotated[str | None, Query(max_length=256)] = None,
) -> AlertListResponse:
    return await list_alerts(
        session,
        limit=limit,
        cursor=cursor,
        status=status,
        severity=severity,
        rule_key=rule_key,
        identity_name=identity_name,
        asset_name=asset_name,
    )


@router.get("/{alert_id}", response_model=AlertView)
async def get_alert_route(
    alert_id: uuid.UUID,
    _principal: Annotated[Principal, Depends(require_permission(PermissionName.ALERTS_READ.value))],
    session: Annotated[AsyncSession, Depends(get_session)],
) -> AlertView:
    return await alert_view(session, alert_id)


@router.get("/{alert_id}/notes", response_model=list[AlertNoteView])
async def list_alert_notes_route(
    alert_id: uuid.UUID,
    _principal: Annotated[Principal, Depends(require_permission(PermissionName.ALERTS_READ.value))],
    session: Annotated[AsyncSession, Depends(get_session)],
) -> list[AlertNoteView]:
    view = await alert_view(session, alert_id)
    return view.notes


@router.patch("/{alert_id}", response_model=AlertView)
async def update_alert_route(
    alert_id: uuid.UUID,
    payload: AlertUpdateRequest,
    request: Request,
    principal: Annotated[
        Principal, Depends(require_permission(PermissionName.ALERTS_FEEDBACK.value))
    ],
    session: Annotated[AsyncSession, Depends(get_session)],
) -> AlertView:
    view = await update_alert(
        session,
        alert_id,
        status=payload.status,
        assigned_to=payload.assigned_to,
        assignment_provided="assigned_to" in payload.model_fields_set,
        actor_id=principal.user.id,
        actor_ip=client_ip(request),
    )
    await session.commit()
    return view


@router.post("/{alert_id}/feedback", response_model=AlertView)
async def create_alert_feedback_route(
    alert_id: uuid.UUID,
    payload: AlertFeedbackRequest,
    request: Request,
    principal: Annotated[
        Principal, Depends(require_permission(PermissionName.ALERTS_FEEDBACK.value))
    ],
    session: Annotated[AsyncSession, Depends(get_session)],
) -> AlertView:
    view = await add_feedback(
        session,
        alert_id,
        label=payload.label,
        reason=payload.reason,
        actor_id=principal.user.id,
        actor_ip=client_ip(request),
    )
    await session.commit()
    return view


@router.post("/{alert_id}/notes", response_model=AlertView)
async def create_alert_note_route(
    alert_id: uuid.UUID,
    payload: AlertNoteRequest,
    request: Request,
    principal: Annotated[
        Principal, Depends(require_permission(PermissionName.ALERTS_FEEDBACK.value))
    ],
    session: Annotated[AsyncSession, Depends(get_session)],
) -> AlertView:
    view = await add_note(
        session,
        alert_id,
        note=payload.note,
        actor_id=principal.user.id,
        actor_ip=client_ip(request),
    )
    await session.commit()
    return view
