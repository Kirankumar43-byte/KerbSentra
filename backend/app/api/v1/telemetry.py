from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import Principal, require_permission
from app.core.db import get_session
from app.core.permissions import PermissionName
from app.schemas.telemetry import TelemetryGapsResponse, TelemetryHealthResponse
from app.services.telemetry import build_gaps_response, build_health_response

router = APIRouter(prefix="/telemetry", tags=["telemetry"])


@router.get("/health", response_model=TelemetryHealthResponse)
async def telemetry_health_route(
    _principal: Annotated[
        Principal, Depends(require_permission(PermissionName.TELEMETRY_READ.value))
    ],
    session: Annotated[AsyncSession, Depends(get_session)],
) -> TelemetryHealthResponse:
    return await build_health_response(session)


@router.get("/gaps", response_model=TelemetryGapsResponse)
async def telemetry_gaps_route(
    _principal: Annotated[
        Principal, Depends(require_permission(PermissionName.TELEMETRY_READ.value))
    ],
    session: Annotated[AsyncSession, Depends(get_session)],
) -> TelemetryGapsResponse:
    return await build_gaps_response(session)
