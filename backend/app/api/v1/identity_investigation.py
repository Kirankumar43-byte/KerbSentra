from __future__ import annotations

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import Principal, require_permission
from app.core.db import get_session
from app.core.permissions import PermissionName
from app.schemas.analytics import (
    AssetInvestigationView,
    CorrelationListResponse,
    IdentityInvestigationView,
    IdentityRiskProfileView,
    TimelineResponse,
)
from app.services.analytics import (
    asset_investigation,
    build_timeline_response,
    identity_investigation,
    list_correlations,
    risk_profile,
)

router = APIRouter(prefix="/identities", tags=["identity-investigation"])
asset_router = APIRouter(prefix="/assets", tags=["asset-investigation"])


@router.get("/{identity_id}/risk", response_model=IdentityRiskProfileView)
async def identity_risk_route(
    identity_id: uuid.UUID,
    _principal: Annotated[
        Principal, Depends(require_permission(PermissionName.IDENTITIES_READ.value))
    ],
    session: Annotated[AsyncSession, Depends(get_session)],
) -> IdentityRiskProfileView:
    return await risk_profile(session, identity_id)


@router.get("/{identity_id}/investigation", response_model=IdentityInvestigationView)
async def identity_investigation_route(
    identity_id: uuid.UUID,
    _principal: Annotated[
        Principal, Depends(require_permission(PermissionName.IDENTITIES_READ.value))
    ],
    session: Annotated[AsyncSession, Depends(get_session)],
) -> IdentityInvestigationView:
    return await identity_investigation(session, identity_id)


@router.get("/{identity_id}/timeline", response_model=TimelineResponse)
async def identity_timeline_route(
    identity_id: uuid.UUID,
    _principal: Annotated[
        Principal, Depends(require_permission(PermissionName.IDENTITIES_READ.value))
    ],
    session: Annotated[AsyncSession, Depends(get_session)],
) -> TimelineResponse:
    return await build_timeline_response(
        session,
        identity_id=identity_id,
        asset_id=None,
        start=None,
        end=None,
        limit=100,
        cursor=None,
        display_timezone="UTC",
        severity=None,
        search=None,
    )


@router.get("/{identity_id}/correlations", response_model=CorrelationListResponse)
async def identity_correlations_route(
    identity_id: uuid.UUID,
    _principal: Annotated[
        Principal, Depends(require_permission(PermissionName.IDENTITIES_READ.value))
    ],
    session: Annotated[AsyncSession, Depends(get_session)],
) -> CorrelationListResponse:
    return await list_correlations(
        session,
        limit=100,
        cursor=None,
        identity_id=identity_id,
        asset_id=None,
        basis=None,
        rule_id=None,
        start=None,
        end=None,
    )


@asset_router.get("/{asset_id}/investigation", response_model=AssetInvestigationView)
async def asset_investigation_route(
    asset_id: uuid.UUID,
    _principal: Annotated[Principal, Depends(require_permission(PermissionName.ASSETS_READ.value))],
    session: Annotated[AsyncSession, Depends(get_session)],
) -> AssetInvestigationView:
    return await asset_investigation(session, asset_id)
