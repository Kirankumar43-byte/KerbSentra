from __future__ import annotations

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Query, Request
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import Principal, client_ip, require_audited_permission
from app.core.config import get_settings
from app.core.db import get_session
from app.core.permissions import PermissionName
from app.schemas.intel import (
    IntelEnrichRequest,
    IntelEnrichResponse,
    IntelIndicatorDetailResponse,
    IntelIndicatorListResponse,
    IntelStatusResponse,
)
from app.services.intel import enrich_indicator, get_indicator, intel_status, list_indicators

settings = get_settings()
router = APIRouter(prefix="/intel", tags=["intel"])


@router.get("/status", response_model=IntelStatusResponse)
async def intel_status_route(
    _principal: Annotated[
        Principal,
        Depends(require_audited_permission(PermissionName.INTEL_READ.value, "intel.status_denied")),
    ],
) -> IntelStatusResponse:
    return await intel_status()


@router.post("/enrich", response_model=IntelEnrichResponse)
async def enrich_route(
    payload: IntelEnrichRequest,
    request: Request,
    principal: Annotated[
        Principal,
        Depends(
            require_audited_permission(PermissionName.INTEL_WRITE.value, "intel.enrich_denied")
        ),
    ],
    session: Annotated[AsyncSession, Depends(get_session)],
) -> IntelEnrichResponse:
    return await enrich_indicator(
        session,
        payload=payload,
        actor_id=principal.user.id,
        source_ip=client_ip(request),
    )


@router.get("/indicators", response_model=IntelIndicatorListResponse)
async def list_indicators_route(
    _principal: Annotated[
        Principal,
        Depends(require_audited_permission(PermissionName.INTEL_READ.value, "intel.list_denied")),
    ],
    session: Annotated[AsyncSession, Depends(get_session)],
    limit: Annotated[int, Query(ge=1, le=100)] = 100,
    cursor: str | None = None,
) -> IntelIndicatorListResponse:
    return await list_indicators(
        session, limit=min(limit, settings.threat_intel_max_indicators), cursor=cursor
    )


@router.get("/indicators/{indicator_id}", response_model=IntelIndicatorDetailResponse)
async def get_indicator_route(
    indicator_id: uuid.UUID,
    _principal: Annotated[
        Principal,
        Depends(require_audited_permission(PermissionName.INTEL_READ.value, "intel.detail_denied")),
    ],
    session: Annotated[AsyncSession, Depends(get_session)],
) -> IntelIndicatorDetailResponse:
    return await get_indicator(session, indicator_id)
