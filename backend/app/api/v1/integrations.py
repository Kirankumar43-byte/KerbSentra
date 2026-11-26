from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, Query, Request
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import Principal, client_ip, require_permission
from app.core.db import get_session
from app.core.permissions import PermissionName
from app.schemas.entities import WindowsEndpointsResponse
from app.schemas.integrations import (
    FixtureIngestRequest,
    FixtureIngestResult,
    IntegrationOperationRequest,
    IntegrationOperationResult,
    IntegrationStatusListResponse,
)
from app.services.audit import write_audit
from app.services.entities import windows_endpoints
from app.services.integrations_service import (
    ingest_wazuh_fixture,
    list_statuses,
    sync_integration,
    validate_integration,
)

router = APIRouter(prefix="/integrations", tags=["integrations"])


@router.get("/status", response_model=IntegrationStatusListResponse)
async def integration_status_route(
    _principal: Annotated[
        Principal, Depends(require_permission(PermissionName.INTEGRATIONS_READ.value))
    ],
    session: Annotated[AsyncSession, Depends(get_session)],
) -> IntegrationStatusListResponse:
    result = await list_statuses(session)
    await session.commit()
    return result


@router.post("/validate", response_model=IntegrationOperationResult)
async def validate_integration_route(
    payload: IntegrationOperationRequest,
    request: Request,
    principal: Annotated[
        Principal, Depends(require_permission(PermissionName.INTEGRATIONS_WRITE.value))
    ],
    session: Annotated[AsyncSession, Depends(get_session)],
) -> IntegrationOperationResult:
    result = await validate_integration(session, payload.kind)
    await write_audit(
        session,
        action="integration.validated",
        actor_user_id=principal.user.id,
        source_ip=client_ip(request),
        target_type="integration",
        context={"kind": payload.kind, "mode": result.mode, "status": result.status},
    )
    await session.commit()
    return result


@router.post("/sync", response_model=IntegrationOperationResult)
async def sync_integration_route(
    payload: IntegrationOperationRequest,
    request: Request,
    principal: Annotated[
        Principal, Depends(require_permission(PermissionName.INTEGRATIONS_SYNC.value))
    ],
    session: Annotated[AsyncSession, Depends(get_session)],
) -> IntegrationOperationResult:
    result = await sync_integration(session, payload.kind)
    await write_audit(
        session,
        action="integration.synced",
        actor_user_id=principal.user.id,
        source_ip=client_ip(request),
        target_type="integration",
        context={"kind": payload.kind, "mode": result.mode, "counts": result.counts},
    )
    await session.commit()
    return result


@router.post("/ingest-fixture", response_model=FixtureIngestResult)
async def ingest_fixture_route(
    payload: FixtureIngestRequest,
    request: Request,
    principal: Annotated[
        Principal, Depends(require_permission(PermissionName.INTEGRATIONS_SYNC.value))
    ],
    session: Annotated[AsyncSession, Depends(get_session)],
) -> FixtureIngestResult:
    result = await ingest_wazuh_fixture(
        session, source_name=payload.source_name, client_ip=client_ip(request)
    )
    await write_audit(
        session,
        action="integration.fixture_ingested",
        actor_user_id=principal.user.id,
        source_ip=client_ip(request),
        target_type="integration",
        context={
            "kind": "wazuh",
            "source_name": result.source_name,
            "accepted": result.accepted,
        },
    )
    await session.commit()
    return FixtureIngestResult(
        source_id=result.source_id,
        source_name=result.source_name,
        source_type=result.source_type,
        data_class=result.data_class,
        received=result.received,
        accepted=result.accepted,
        duplicate=result.duplicate,
        malformed=result.malformed,
        limitations=[
            "Fixture telemetry is synthetic_fixture, not lab-live telemetry.",
            "Ingestion does not prove a Wazuh manager or agent is connected.",
        ],
    )


@router.get("/windows-endpoints", response_model=WindowsEndpointsResponse)
async def windows_endpoints_route(
    _principal: Annotated[Principal, Depends(require_permission(PermissionName.ASSETS_READ.value))],
    session: Annotated[AsyncSession, Depends(get_session)],
    limit: Annotated[int, Query(ge=1, le=500)] = 200,
) -> WindowsEndpointsResponse:
    return await windows_endpoints(session, limit=limit)
