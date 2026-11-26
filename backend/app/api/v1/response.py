from __future__ import annotations

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Query, Request
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import Principal, client_ip, require_audited_permission
from app.core.db import get_session
from app.core.permissions import PermissionName
from app.schemas.response import (
    PlaybookListResponse,
    ResponseApprovalView,
    ResponseDecisionRequest,
    ResponseExecutionView,
    ResponseRequestCreate,
    ResponseRequestListResponse,
)
from app.services.response_simulation import (
    create_response_request,
    decide_response_request,
    execute_response,
    get_response_execution,
    get_response_request,
    list_playbooks,
    list_response_requests,
)

router = APIRouter(prefix="/response", tags=["response-simulation"])
playbooks_router = APIRouter(prefix="/playbooks", tags=["response-playbooks"])


@playbooks_router.get("", response_model=PlaybookListResponse)
async def list_playbooks_route(
    _principal: Annotated[
        Principal,
        Depends(
            require_audited_permission(PermissionName.RESPONSE_READ.value, "response.read_denied")
        ),
    ],
    session: Annotated[AsyncSession, Depends(get_session)],
) -> PlaybookListResponse:
    return await list_playbooks(session)


@router.get("/requests", response_model=ResponseRequestListResponse)
async def list_response_requests_route(
    _principal: Annotated[
        Principal,
        Depends(
            require_audited_permission(PermissionName.RESPONSE_READ.value, "response.read_denied")
        ),
    ],
    session: Annotated[AsyncSession, Depends(get_session)],
    incident_id: uuid.UUID | None = None,
    limit: Annotated[int, Query(ge=1, le=200)] = 100,
    cursor: str | None = None,
) -> ResponseRequestListResponse:
    return await list_response_requests(
        session, incident_id=incident_id, limit=limit, cursor=cursor
    )


@router.post("/requests", response_model=ResponseApprovalView, status_code=201)
async def create_response_request_route(
    payload: ResponseRequestCreate,
    request: Request,
    principal: Annotated[
        Principal,
        Depends(
            require_audited_permission(
                PermissionName.RESPONSE_REQUEST.value, "response.request_denied"
            )
        ),
    ],
    session: Annotated[AsyncSession, Depends(get_session)],
) -> ResponseApprovalView:
    return await create_response_request(
        session,
        payload=payload,
        actor_id=principal.user.id,
        actor_ip=client_ip(request),
    )


@router.get("/requests/{approval_id}", response_model=ResponseApprovalView)
async def get_response_request_route(
    approval_id: uuid.UUID,
    _principal: Annotated[
        Principal,
        Depends(
            require_audited_permission(PermissionName.RESPONSE_READ.value, "response.read_denied")
        ),
    ],
    session: Annotated[AsyncSession, Depends(get_session)],
) -> ResponseApprovalView:
    return await get_response_request(session, approval_id)


@router.post("/requests/{approval_id}/decision", response_model=ResponseApprovalView)
async def decide_response_request_route(
    approval_id: uuid.UUID,
    payload: ResponseDecisionRequest,
    request: Request,
    principal: Annotated[
        Principal,
        Depends(
            require_audited_permission(
                PermissionName.RESPONSE_APPROVE.value, "response.approve_denied"
            )
        ),
    ],
    session: Annotated[AsyncSession, Depends(get_session)],
) -> ResponseApprovalView:
    return await decide_response_request(
        session,
        approval_id=approval_id,
        payload=payload,
        actor_id=principal.user.id,
        actor_ip=client_ip(request),
        principal=principal,
        path=request.url.path,
    )


@router.post(
    "/requests/{approval_id}/execute", response_model=ResponseExecutionView, status_code=201
)
async def execute_response_route(
    approval_id: uuid.UUID,
    request: Request,
    principal: Annotated[
        Principal,
        Depends(
            require_audited_permission(
                PermissionName.RESPONSE_EXECUTE.value, "response.execute_denied"
            )
        ),
    ],
    session: Annotated[AsyncSession, Depends(get_session)],
) -> ResponseExecutionView:
    return await execute_response(
        session,
        approval_id=approval_id,
        actor_id=principal.user.id,
        actor_ip=client_ip(request),
        principal=principal,
        path=request.url.path,
    )


@router.get("/executions/{execution_id}", response_model=ResponseExecutionView)
async def get_response_execution_route(
    execution_id: uuid.UUID,
    _principal: Annotated[
        Principal,
        Depends(
            require_audited_permission(PermissionName.RESPONSE_READ.value, "response.read_denied")
        ),
    ],
    session: Annotated[AsyncSession, Depends(get_session)],
) -> ResponseExecutionView:
    return await get_response_execution(session, execution_id)
