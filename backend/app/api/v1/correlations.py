from __future__ import annotations

import uuid
from datetime import datetime
from typing import Annotated

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import Principal, require_permission
from app.core.db import get_session
from app.core.permissions import PermissionName
from app.schemas.analytics import CorrelationListResponse, GraphResponse
from app.services.analytics import correlation_graph, list_correlations

router = APIRouter(prefix="/correlations", tags=["correlations"])


@router.get("/graph", response_model=GraphResponse)
async def correlation_graph_route(
    _principal: Annotated[Principal, Depends(require_permission(PermissionName.GRAPH_READ.value))],
    session: Annotated[AsyncSession, Depends(get_session)],
    identity_id: uuid.UUID | None = None,
    asset_id: uuid.UUID | None = None,
    basis: Annotated[str | None, Query(pattern="^(observed|inferred)$")] = None,
    start: datetime | None = None,
    end: datetime | None = None,
    limit: Annotated[int, Query(ge=1, le=200)] = 100,
) -> GraphResponse:
    return await correlation_graph(
        session,
        identity_id=identity_id,
        asset_id=asset_id,
        basis=basis,
        start=start,
        end=end,
        limit=limit,
    )


@router.get("", response_model=CorrelationListResponse)
async def correlation_list_route(
    _principal: Annotated[Principal, Depends(require_permission(PermissionName.GRAPH_READ.value))],
    session: Annotated[AsyncSession, Depends(get_session)],
    limit: Annotated[int, Query(ge=1, le=200)] = 100,
    cursor: str | None = None,
    identity_id: uuid.UUID | None = None,
    asset_id: uuid.UUID | None = None,
    basis: Annotated[str | None, Query(pattern="^(observed|inferred)$")] = None,
    rule_id: Annotated[str | None, Query(max_length=64)] = None,
    start: datetime | None = None,
    end: datetime | None = None,
) -> CorrelationListResponse:
    return await list_correlations(
        session,
        limit=limit,
        cursor=cursor,
        identity_id=identity_id,
        asset_id=asset_id,
        basis=basis,
        rule_id=rule_id,
        start=start,
        end=end,
    )
