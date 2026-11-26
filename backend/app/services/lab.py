from __future__ import annotations

import uuid
from datetime import datetime
from typing import cast

from pydantic import ValidationError
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.errors import AppError
from app.core.time import utc_now
from app.models import LabAuthorization
from app.schemas.lab import (
    LabAuthorizationCreateRequest,
    LabAuthorizationListResponse,
    LabAuthorizationStatus,
    LabAuthorizationView,
    LabScope,
    LabStatusView,
)

settings = get_settings()

_LAB_STATUS_LIMITATIONS = (
    "Lab authorization records do not prove that a lab host or collector is online.",
    "Lab-live ingestion is blocked when no current authorization covers the source.",
    "No directory or Wazuh credential value is stored in an authorization record.",
)


def _scope(row: LabAuthorization) -> LabScope:
    try:
        return LabScope.model_validate(row.scope)
    except ValidationError:
        return LabScope()


def _view(row: LabAuthorization, now: datetime) -> LabAuthorizationView:
    status = cast(LabAuthorizationStatus, row.status)
    if status == "active" and now >= row.expires_at:
        status = "expired"
    return LabAuthorizationView(
        id=row.id,
        lab_name=row.lab_name,
        status=status,
        scope=_scope(row),
        authorized_by=row.authorized_by,
        approved_by_user_id=row.approved_by_user_id,
        starts_at=row.starts_at,
        expires_at=row.expires_at,
        revoked_at=row.revoked_at,
        notes=row.notes,
        created_at=row.created_at,
        is_current=(
            status == "active" and row.revoked_at is None and row.starts_at <= now < row.expires_at
        ),
    )


async def current_lab_authorization(
    session: AsyncSession,
    *,
    now: datetime | None = None,
    source_type: str | None = None,
    host: str | None = None,
) -> LabAuthorization | None:
    checked_at = now or utc_now()
    rows = (
        await session.scalars(
            select(LabAuthorization)
            .where(LabAuthorization.status == "active")
            .where(LabAuthorization.revoked_at.is_(None))
            .where(LabAuthorization.starts_at <= checked_at)
            .where(LabAuthorization.expires_at > checked_at)
            .order_by(LabAuthorization.expires_at.desc())
        )
    ).all()
    for row in rows:
        scope = _scope(row)
        if source_type is not None and scope.source_types and source_type not in scope.source_types:
            continue
        if host and (scope.hosts or scope.domains):
            host_value = host.lower()
            host_match = any(host_value == value.lower() for value in scope.hosts)
            domain_match = any(host_value.endswith(f".{value.lower()}") for value in scope.domains)
            exact_domain = any(host_value == value.lower() for value in scope.domains)
            if not (host_match or domain_match or exact_domain):
                continue
        return row
    return None


async def require_lab_authorization(
    session: AsyncSession,
    *,
    data_class: str,
    source_type: str,
    source_name: str,
) -> LabAuthorization | None:
    if data_class != "lab_live" or not settings.lab_authorization_required:
        return None
    authorization = await current_lab_authorization(
        session, source_type=source_type, host=source_name
    )
    if authorization is None:
        raise AppError(
            409,
            "lab.authorization_required",
            "lab-live telemetry requires a current lab authorization",
        )
    return authorization


async def list_authorizations(session: AsyncSession) -> LabAuthorizationListResponse:
    rows = (
        await session.scalars(select(LabAuthorization).order_by(LabAuthorization.created_at.desc()))
    ).all()
    now = utc_now()
    return LabAuthorizationListResponse(items=[_view(row, now) for row in rows])


async def create_authorization(
    session: AsyncSession,
    payload: LabAuthorizationCreateRequest,
    *,
    actor_id: uuid.UUID,
) -> LabAuthorizationView:
    if payload.expires_at <= payload.starts_at:
        raise AppError(422, "lab.invalid_window", "expires_at must be later than starts_at")
    row = LabAuthorization(
        lab_name=payload.lab_name.strip(),
        status="active",
        scope=payload.scope.model_dump(mode="json"),
        authorized_by=payload.authorized_by.strip(),
        approved_by_user_id=actor_id,
        starts_at=payload.starts_at,
        expires_at=payload.expires_at,
        notes=payload.notes,
    )
    session.add(row)
    await session.flush()
    return _view(row, utc_now())


async def revoke_authorization(
    session: AsyncSession, authorization_id: uuid.UUID, *, now: datetime | None = None
) -> LabAuthorizationView:
    row = await session.get(LabAuthorization, authorization_id)
    if row is None:
        raise AppError(404, "lab.authorization_not_found", "lab authorization was not found")
    if row.status != "revoked":
        row.status = "revoked"
        row.revoked_at = now or utc_now()
    await session.flush()
    return _view(row, now or utc_now())


async def lab_status(session: AsyncSession) -> LabStatusView:
    now = utc_now()
    authorization = await current_lab_authorization(session, now=now)
    return LabStatusView(
        current_authorization=_view(authorization, now) if authorization else None,
        lab_live_ingestion_allowed=(
            settings.lab_authorization_required is False or authorization is not None
        ),
        limitations=list(_LAB_STATUS_LIMITATIONS),
    )
