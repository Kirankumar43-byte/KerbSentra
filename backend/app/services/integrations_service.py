from __future__ import annotations

from datetime import datetime
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.errors import AppError
from app.core.time import utc_now
from app.models import IntegrationStatus
from app.schemas.integrations import (
    IntegrationKind,
    IntegrationOperationResult,
    IntegrationStatusListResponse,
    IntegrationStatusView,
)
from app.services.entities import sync_directory_snapshot
from app.services.ingestion import ingest_batch
from app.services.integrations import (
    DirectoryFixtureAdapter,
    DirectoryLiveAdapter,
    WazuhFixtureAdapter,
    WazuhLiveAdapter,
)

settings = get_settings()

_INTEGRATION_LIMITATIONS = (
    "Live Wazuh and directory connectors are disabled and unverified in this build.",
    "Fixture data is labeled synthetic_fixture and is not lab-live telemetry.",
    "Status comes from configuration and fixture validation, not agent liveness.",
    "Secret values are never stored in integration status rows or returned by the API.",
)


def _default_values(kind: IntegrationKind) -> dict[str, Any]:
    if kind == "wazuh":
        mode = settings.wazuh_integration_mode
        return {
            "name": "wazuh",
            "kind": "wazuh",
            "mode": mode,
            "status": "fixture"
            if mode == "fixture"
            else "blocked"
            if mode == "live"
            else "disabled",
            "endpoint": settings.wazuh_api_base_url or None,
            "secret_ref": settings.wazuh_api_secret_ref or None,
            "api_version": settings.wazuh_api_version if mode == "live" else None,
            "validation_status": "not_validated",
            "counts": {},
            "detail": {"configuration_mode": mode},
        }
    mode = settings.directory_integration_mode
    return {
        "name": "directory",
        "kind": "directory",
        "mode": mode,
        "status": "fixture" if mode == "fixture" else "blocked" if mode == "live" else "disabled",
        "endpoint": settings.directory_host or None,
        "secret_ref": settings.directory_secret_ref or None,
        "api_version": None,
        "validation_status": "not_validated",
        "counts": {},
        "detail": {
            "configuration_mode": mode,
            "base_dn_configured": bool(settings.directory_base_dn),
            "read_only": settings.directory_read_only,
        },
    }


async def ensure_status_rows(session: AsyncSession) -> list[IntegrationStatus]:
    rows = {row.name: row for row in (await session.scalars(select(IntegrationStatus))).all()}
    for kind in ("wazuh", "directory"):
        if kind not in rows:
            row = IntegrationStatus(**_default_values(kind))
            session.add(row)
            rows[kind] = row
    await session.flush()
    return [rows["wazuh"], rows["directory"]]


async def list_statuses(session: AsyncSession) -> IntegrationStatusListResponse:
    rows = await ensure_status_rows(session)
    return IntegrationStatusListResponse(
        items=[IntegrationStatusView.model_validate(row, from_attributes=True) for row in rows],
        limitations=list(_INTEGRATION_LIMITATIONS),
    )


def _adapter(kind: IntegrationKind) -> Any:
    if kind == "wazuh":
        if settings.wazuh_integration_mode == "fixture":
            return WazuhFixtureAdapter()
        return WazuhLiveAdapter(settings)
    if settings.directory_integration_mode == "fixture":
        return DirectoryFixtureAdapter()
    return DirectoryLiveAdapter()


async def _record_result(
    session: AsyncSession,
    kind: IntegrationKind,
    *,
    status: str,
    validation_status: str,
    counts: dict[str, int],
    detail: dict[str, Any],
    now: datetime,
) -> IntegrationStatusView:
    rows = await ensure_status_rows(session)
    row = next(item for item in rows if item.name == kind)
    row.status = status
    row.validation_status = validation_status
    row.counts = counts
    row.detail = detail
    row.last_validated_at = now
    row.last_success_at = now
    row.last_error_at = None
    row.last_error_code = None
    row.last_error_detail = None
    await session.flush()
    return IntegrationStatusView.model_validate(row, from_attributes=True)


async def _record_error(session: AsyncSession, kind: IntegrationKind, error: AppError) -> None:
    rows = await ensure_status_rows(session)
    row = next(item for item in rows if item.name == kind)
    now = utc_now()
    row.status = "blocked"
    row.validation_status = "failed"
    row.last_error_at = now
    row.last_error_code = error.code
    row.last_error_detail = error.message[:500]
    await session.flush()


async def validate_integration(
    session: AsyncSession, kind: IntegrationKind
) -> IntegrationOperationResult:
    now = utc_now()
    try:
        detail = dict(_adapter(kind).validate())
    except AppError as exc:
        await _record_error(session, kind, exc)
        raise
    mode = (
        settings.wazuh_integration_mode if kind == "wazuh" else settings.directory_integration_mode
    )
    status = "fixture" if mode == "fixture" else "blocked"
    view = await _record_result(
        session,
        kind,
        status=status,
        validation_status="validated_fixture" if mode == "fixture" else "not_verified",
        counts={},
        detail=detail,
        now=now,
    )
    return IntegrationOperationResult(kind=kind, mode=view.mode, status=view.status, detail=detail)


async def sync_integration(
    session: AsyncSession, kind: IntegrationKind
) -> IntegrationOperationResult:
    now = utc_now()
    try:
        adapter = _adapter(kind)
        if kind == "directory":
            snapshot = adapter.fetch()
            counts = await sync_directory_snapshot(session, snapshot, observed_at=now)
            detail = dict(adapter.validate())
            detail["live_directory_checked"] = False
            status = "fixture"
        else:
            detail = dict(adapter.validate())
            counts = {"fixture_events": int(detail.get("event_count", 0))}
            status = "fixture"
    except AppError as exc:
        await _record_error(session, kind, exc)
        raise
    view = await _record_result(
        session,
        kind,
        status=status,
        validation_status="synced_fixture",
        counts=counts,
        detail=detail,
        now=now,
    )
    return IntegrationOperationResult(
        kind=kind, mode=view.mode, status=view.status, detail=detail, counts=counts
    )


async def ingest_wazuh_fixture(
    session: AsyncSession,
    *,
    source_name: str,
    client_ip: str,
) -> Any:
    now = utc_now()
    try:
        adapter = _adapter("wazuh")
        batch = adapter.build_batch(source_name)
        result = await ingest_batch(session, batch, batch_key=None, client_ip=client_ip)
    except AppError as exc:
        await _record_error(session, "wazuh", exc)
        raise
    counts = {
        "received": result.received,
        "accepted": result.accepted,
        "duplicate": result.duplicate,
        "malformed": result.malformed,
    }
    await _record_result(
        session,
        "wazuh",
        status="fixture",
        validation_status="fixture_ingested",
        counts=counts,
        detail={"source_name": result.source_name, "live_manager_checked": False},
        now=now,
    )
    return result
