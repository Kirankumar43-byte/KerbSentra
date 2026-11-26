from __future__ import annotations

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Request
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import Principal, client_ip, require_permission
from app.core.db import get_session
from app.core.permissions import PermissionName
from app.schemas.lab import (
    LabAuthorizationCreateRequest,
    LabAuthorizationListResponse,
    LabAuthorizationView,
    LabStatusView,
)
from app.services.audit import write_audit
from app.services.lab import (
    create_authorization,
    lab_status,
    list_authorizations,
    revoke_authorization,
)

router = APIRouter(prefix="/lab", tags=["lab"])


@router.get("/status", response_model=LabStatusView)
async def lab_status_route(
    _principal: Annotated[
        Principal, Depends(require_permission(PermissionName.INTEGRATIONS_READ.value))
    ],
    session: Annotated[AsyncSession, Depends(get_session)],
) -> LabStatusView:
    return await lab_status(session)


@router.get("/authorizations", response_model=LabAuthorizationListResponse)
async def list_authorizations_route(
    _principal: Annotated[
        Principal, Depends(require_permission(PermissionName.INTEGRATIONS_READ.value))
    ],
    session: Annotated[AsyncSession, Depends(get_session)],
) -> LabAuthorizationListResponse:
    return await list_authorizations(session)


@router.post("/authorizations", response_model=LabAuthorizationView, status_code=201)
async def create_authorization_route(
    payload: LabAuthorizationCreateRequest,
    request: Request,
    principal: Annotated[
        Principal, Depends(require_permission(PermissionName.LAB_AUTHORIZE.value))
    ],
    session: Annotated[AsyncSession, Depends(get_session)],
) -> LabAuthorizationView:
    view = await create_authorization(session, payload, actor_id=principal.user.id)
    await write_audit(
        session,
        action="lab.authorization_created",
        actor_user_id=principal.user.id,
        source_ip=client_ip(request),
        target_type="lab_authorization",
        target_id=view.id,
        context={"lab_name": view.lab_name, "expires_at": view.expires_at.isoformat()},
    )
    await session.commit()
    return view


@router.post("/authorizations/{authorization_id}/revoke", response_model=LabAuthorizationView)
async def revoke_authorization_route(
    authorization_id: uuid.UUID,
    request: Request,
    principal: Annotated[
        Principal, Depends(require_permission(PermissionName.LAB_AUTHORIZE.value))
    ],
    session: Annotated[AsyncSession, Depends(get_session)],
) -> LabAuthorizationView:
    view = await revoke_authorization(session, authorization_id)
    await write_audit(
        session,
        action="lab.authorization_revoked",
        actor_user_id=principal.user.id,
        source_ip=client_ip(request),
        target_type="lab_authorization",
        target_id=view.id,
        context={"lab_name": view.lab_name},
    )
    await session.commit()
    return view
