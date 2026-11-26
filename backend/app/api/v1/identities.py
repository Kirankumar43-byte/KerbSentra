from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import Principal, require_permission
from app.core.db import get_session
from app.core.permissions import PermissionName
from app.schemas.entities import IdentityListResponse
from app.services.entities import list_identities

router = APIRouter(prefix="/identities", tags=["identities"])


@router.get("", response_model=IdentityListResponse)
async def list_identities_route(
    _principal: Annotated[
        Principal, Depends(require_permission(PermissionName.IDENTITIES_READ.value))
    ],
    session: Annotated[AsyncSession, Depends(get_session)],
    limit: Annotated[int, Query(ge=1, le=500)] = 100,
    cursor: str | None = None,
    source: str | None = Query(default=None, max_length=32),
    kind: str | None = Query(default=None, max_length=24),
) -> IdentityListResponse:
    return await list_identities(session, limit=limit, cursor=cursor, source=source, kind=kind)
