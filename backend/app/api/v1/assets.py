from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import Principal, require_permission
from app.core.db import get_session
from app.core.permissions import PermissionName
from app.schemas.entities import AssetListResponse
from app.services.entities import list_assets

router = APIRouter(prefix="/assets", tags=["assets"])


@router.get("", response_model=AssetListResponse)
async def list_assets_route(
    _principal: Annotated[Principal, Depends(require_permission(PermissionName.ASSETS_READ.value))],
    session: Annotated[AsyncSession, Depends(get_session)],
    limit: Annotated[int, Query(ge=1, le=500)] = 100,
    cursor: str | None = None,
    source: str | None = Query(default=None, max_length=32),
    asset_type: str | None = Query(default=None, max_length=24),
) -> AssetListResponse:
    return await list_assets(
        session,
        limit=limit,
        cursor=cursor,
        source=source,
        asset_type=asset_type,
    )
