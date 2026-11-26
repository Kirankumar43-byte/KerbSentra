from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import Principal, require_permission
from app.core.db import get_session
from app.core.permissions import PermissionName
from app.schemas.detections import CoverageResponse
from app.services.detections import coverage

router = APIRouter(prefix="/coverage", tags=["detections"])


@router.get("", response_model=CoverageResponse)
async def coverage_route(
    _principal: Annotated[Principal, Depends(require_permission(PermissionName.RULES_READ.value))],
    session: Annotated[AsyncSession, Depends(get_session)],
) -> CoverageResponse:
    return await coverage(session)
