from __future__ import annotations

import uuid
from datetime import datetime
from typing import Annotated

from fastapi import APIRouter, Depends, Query, Request
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import Principal, client_ip, require_permission
from app.core.db import get_session
from app.core.permissions import PermissionName
from app.schemas.analytics import (
    AnalyticsOperationResult,
    BehaviorAnomalyListResponse,
    PrivilegeExposureListResponse,
    RiskOverviewResponse,
)
from app.services.analytics import (
    list_anomalies,
    privilege_exposure_list,
    recalculate_risk,
    replay_correlations,
    risk_overview,
)

router = APIRouter(prefix="/analytics", tags=["analytics"])


@router.get("/identity-risk", response_model=RiskOverviewResponse)
async def identity_risk_overview_route(
    _principal: Annotated[
        Principal, Depends(require_permission(PermissionName.IDENTITIES_READ.value))
    ],
    session: Annotated[AsyncSession, Depends(get_session)],
    limit: Annotated[int, Query(ge=1, le=200)] = 100,
    cursor: str | None = None,
    category: Annotated[str | None, Query(max_length=20)] = None,
    status: Annotated[str | None, Query(max_length=24)] = None,
) -> RiskOverviewResponse:
    return await risk_overview(
        session, limit=limit, cursor=cursor, category=category, status=status
    )


@router.get("/identity-anomalies", response_model=BehaviorAnomalyListResponse)
async def identity_anomalies_route(
    _principal: Annotated[
        Principal, Depends(require_permission(PermissionName.IDENTITIES_READ.value))
    ],
    session: Annotated[AsyncSession, Depends(get_session)],
    limit: Annotated[int, Query(ge=1, le=200)] = 100,
    cursor: str | None = None,
    identity_id: uuid.UUID | None = None,
) -> BehaviorAnomalyListResponse:
    return await list_anomalies(session, limit=limit, cursor=cursor, identity_id=identity_id)


@router.get("/privilege-exposure", response_model=PrivilegeExposureListResponse)
async def privilege_exposure_route(
    _principal: Annotated[
        Principal, Depends(require_permission(PermissionName.IDENTITIES_READ.value))
    ],
    session: Annotated[AsyncSession, Depends(get_session)],
    limit: Annotated[int, Query(ge=1, le=200)] = 100,
    cursor: str | None = None,
    verified_only: bool = False,
) -> PrivilegeExposureListResponse:
    return await privilege_exposure_list(
        session, limit=limit, cursor=cursor, verified_only=verified_only
    )


@router.post("/risk/recalculate", response_model=AnalyticsOperationResult)
async def recalculate_risk_route(
    request: Request,
    principal: Annotated[
        Principal, Depends(require_permission(PermissionName.ANALYTICS_REPLAY.value))
    ],
    session: Annotated[AsyncSession, Depends(get_session)],
    identity_id: uuid.UUID | None = None,
) -> AnalyticsOperationResult:
    result = await recalculate_risk(
        session,
        identity_id=identity_id,
        actor_id=principal.user.id,
        actor_ip=client_ip(request),
    )
    await session.commit()
    return result


@router.post("/correlation/replay", response_model=AnalyticsOperationResult)
async def replay_correlations_route(
    request: Request,
    principal: Annotated[
        Principal, Depends(require_permission(PermissionName.ANALYTICS_REPLAY.value))
    ],
    session: Annotated[AsyncSession, Depends(get_session)],
    start: datetime | None = None,
    end: datetime | None = None,
) -> AnalyticsOperationResult:
    result = await replay_correlations(
        session,
        actor_id=principal.user.id,
        actor_ip=client_ip(request),
        start=start,
        end=end,
    )
    await session.commit()
    return result
