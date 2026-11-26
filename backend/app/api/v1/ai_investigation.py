from __future__ import annotations

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Query, Request
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import Principal, client_ip, require_audited_permission, require_permission
from app.core.db import get_session
from app.core.permissions import PermissionName
from app.schemas.ai import (
    InvestigationCreateRequest,
    InvestigationRunListResponse,
    InvestigationRunView,
    ModelConfigurationListResponse,
    ModelConfigurationUpdateRequest,
    ModelConfigurationView,
)
from app.schemas.quality import QualityCheckListResponse, QualityCheckResultView
from app.services.ai_investigation import (
    get_investigation_run,
    list_investigation_runs,
    list_model_configurations,
    run_investigation,
    update_model_configuration,
)
from app.services.quality import list_quality_checks, run_quality_check

router = APIRouter(prefix="/investigations", tags=["ai-investigations"])
configuration_router = APIRouter(prefix="/model-configurations", tags=["ai-model-configurations"])


@router.post("", response_model=InvestigationRunView, status_code=201)
async def run_investigation_route(
    payload: InvestigationCreateRequest,
    request: Request,
    principal: Annotated[Principal, Depends(require_permission(PermissionName.AI_INVOKE.value))],
    session: Annotated[AsyncSession, Depends(get_session)],
) -> InvestigationRunView:
    return await run_investigation(
        session,
        actor_id=principal.user.id,
        actor_ip=client_ip(request),
        payload=payload,
    )


@router.get("", response_model=InvestigationRunListResponse)
async def list_investigation_runs_route(
    _principal: Annotated[Principal, Depends(require_permission(PermissionName.AI_READ.value))],
    session: Annotated[AsyncSession, Depends(get_session)],
    subject_type: Annotated[str | None, Query(pattern="^(identity|asset)$")] = None,
    subject_id: uuid.UUID | None = None,
    incident_id: uuid.UUID | None = None,
    limit: Annotated[int, Query(ge=1, le=200)] = 100,
    cursor: str | None = None,
) -> InvestigationRunListResponse:
    return await list_investigation_runs(
        session,
        subject_type=subject_type,
        subject_id=subject_id,
        incident_id=incident_id,
        limit=limit,
        cursor=cursor,
    )


@router.get("/{run_id}", response_model=InvestigationRunView)
async def get_investigation_run_route(
    run_id: uuid.UUID,
    _principal: Annotated[Principal, Depends(require_permission(PermissionName.AI_READ.value))],
    session: Annotated[AsyncSession, Depends(get_session)],
) -> InvestigationRunView:
    return await get_investigation_run(session, run_id)


@router.post("/{run_id}/quality-checks", response_model=QualityCheckResultView)
async def run_quality_check_route(
    run_id: uuid.UUID,
    request: Request,
    principal: Annotated[
        Principal,
        Depends(
            require_audited_permission(PermissionName.AI_INVOKE.value, "quality.invoke_denied")
        ),
    ],
    session: Annotated[AsyncSession, Depends(get_session)],
) -> QualityCheckResultView:
    return await run_quality_check(
        session,
        run_id=run_id,
        actor_id=principal.user.id,
        source_ip=client_ip(request),
    )


@router.get("/{run_id}/quality-checks", response_model=QualityCheckListResponse)
async def list_quality_checks_route(
    run_id: uuid.UUID,
    _principal: Annotated[
        Principal,
        Depends(require_audited_permission(PermissionName.AI_READ.value, "quality.read_denied")),
    ],
    session: Annotated[AsyncSession, Depends(get_session)],
    limit: Annotated[int, Query(ge=1, le=200)] = 100,
    cursor: str | None = None,
) -> QualityCheckListResponse:
    return await list_quality_checks(session, run_id=run_id, limit=limit, cursor=cursor)


@configuration_router.get("", response_model=ModelConfigurationListResponse)
async def list_model_configurations_route(
    _principal: Annotated[Principal, Depends(require_permission(PermissionName.AI_READ.value))],
    session: Annotated[AsyncSession, Depends(get_session)],
) -> ModelConfigurationListResponse:
    return await list_model_configurations(session)


@configuration_router.put("/{configuration_id}", response_model=ModelConfigurationView)
async def update_model_configuration_route(
    configuration_id: uuid.UUID,
    payload: ModelConfigurationUpdateRequest,
    request: Request,
    principal: Annotated[Principal, Depends(require_permission(PermissionName.AI_CONFIGURE.value))],
    session: Annotated[AsyncSession, Depends(get_session)],
) -> ModelConfigurationView:
    return await update_model_configuration(
        session,
        configuration_id=configuration_id,
        payload=payload,
        actor_id=principal.user.id,
        actor_ip=client_ip(request),
    )
