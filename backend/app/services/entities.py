from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any, cast

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Asset, EventSource, Identity, NormalizedEvent, TelemetryHealth
from app.schemas.entities import (
    AssetListResponse,
    AssetView,
    DataClass,
    DirectorySnapshot,
    EntitySource,
    IdentityListResponse,
    IdentityView,
    WindowsEndpointsResponse,
    WindowsEndpointView,
)

_ENTITY_SOURCES = {"security": "windows_event", "sysmon": "sysmon", "wazuh": "wazuh"}


def _normalized_name(value: str) -> str:
    return value.strip().lower()


def _identity_view(row: Identity) -> IdentityView:
    return IdentityView.model_validate(row, from_attributes=True)


def _asset_view(row: Asset) -> AssetView:
    return AssetView.model_validate(row, from_attributes=True)


async def list_identities(
    session: AsyncSession,
    *,
    limit: int,
    cursor: str | None,
    source: str | None,
    kind: str | None,
) -> IdentityListResponse:
    offset = int(cursor) if cursor and cursor.isdigit() else 0
    query = select(Identity).order_by(Identity.created_at.desc(), Identity.id.desc())
    if source:
        query = query.where(Identity.source == source)
    if kind:
        query = query.where(Identity.kind == kind)
    rows = (await session.scalars(query.offset(offset).limit(limit + 1))).all()
    items = [_identity_view(row) for row in rows[:limit]]
    return IdentityListResponse(
        items=items,
        next_cursor=str(offset + limit) if len(rows) > limit else None,
    )


async def list_assets(
    session: AsyncSession,
    *,
    limit: int,
    cursor: str | None,
    source: str | None,
    asset_type: str | None,
) -> AssetListResponse:
    offset = int(cursor) if cursor and cursor.isdigit() else 0
    query = select(Asset).order_by(Asset.created_at.desc(), Asset.id.desc())
    if source:
        query = query.where(Asset.source == source)
    if asset_type:
        query = query.where(Asset.asset_type == asset_type)
    rows = (await session.scalars(query.offset(offset).limit(limit + 1))).all()
    items = [_asset_view(row) for row in rows[:limit]]
    return AssetListResponse(
        items=items,
        next_cursor=str(offset + limit) if len(rows) > limit else None,
    )


async def sync_directory_snapshot(
    session: AsyncSession, snapshot: DirectorySnapshot, *, observed_at: datetime
) -> dict[str, int]:
    identities_created = 0
    identities_updated = 0
    assets_created = 0
    assets_updated = 0

    for item in snapshot.identities:
        name = _normalized_name(item.normalized_name)
        row = await session.scalar(
            select(Identity).where(
                Identity.source == "active_directory", Identity.normalized_name == name
            )
        )
        if row is None:
            row = await session.scalar(
                select(Identity).where(
                    Identity.source == "active_directory", Identity.object_guid == item.object_guid
                )
            )
            if row is not None:
                row.normalized_name = name
        if row is None:
            row = Identity(
                source="active_directory",
                normalized_name=name,
                observation_count=1,
                last_seen_at=observed_at,
            )
            session.add(row)
            identities_created += 1
        else:
            row.observation_count += 1
            row.last_seen_at = observed_at
            identities_updated += 1
        row.kind = item.kind
        row.object_guid = item.object_guid
        row.sam_account_name = item.sam_account_name
        row.user_principal_name = item.user_principal_name
        row.sid = item.sid
        row.display_name = item.display_name
        row.email = item.email
        row.enabled = item.enabled
        row.privilege_tier = item.privilege_tier
        row.last_logon_at = item.last_logon_at
        row.password_last_set_at = item.password_last_set_at
        row.when_created = item.when_created
        row.data_class = snapshot.data_class
        row.directory_synced = True
        row.attributes = dict(item.attributes)

    for item in snapshot.assets:
        name = _normalized_name(item.normalized_name)
        row = await session.scalar(
            select(Asset).where(Asset.source == "active_directory", Asset.normalized_name == name)
        )
        if row is None:
            row = await session.scalar(
                select(Asset).where(
                    Asset.source == "active_directory", Asset.object_guid == item.object_guid
                )
            )
            if row is not None:
                row.normalized_name = name
        if row is None:
            row = Asset(
                source="active_directory",
                normalized_name=name,
                observation_count=1,
                last_seen_at=observed_at,
            )
            session.add(row)
            assets_created += 1
        else:
            row.observation_count += 1
            row.last_seen_at = observed_at
            assets_updated += 1
        row.asset_type = item.asset_type
        row.object_guid = item.object_guid
        row.hostname = item.hostname
        row.fqdn = item.fqdn
        row.ip_addresses = list(item.ip_addresses)
        row.operating_system = item.operating_system
        row.domain = item.domain
        row.criticality = item.criticality
        row.data_class = snapshot.data_class
        row.directory_synced = True
        row.attributes = dict(item.attributes)

    await session.flush()
    return {
        "identities_created": identities_created,
        "identities_updated": identities_updated,
        "assets_created": assets_created,
        "assets_updated": assets_updated,
    }


async def observe_from_event(session: AsyncSession, event: NormalizedEvent) -> None:
    source = cast(EntitySource, _ENTITY_SOURCES.get(event.provider, "event_observation"))
    data_class = cast(DataClass, event.data_class)
    now = event.occurred_at

    for value in (event.identity_name, event.target_identity_name):
        if not value:
            continue
        name = _normalized_name(value)
        synced = await session.scalar(
            select(Identity)
            .where(Identity.directory_synced.is_(True))
            .where(Identity.normalized_name == name)
            .order_by(Identity.created_at.asc())
            .limit(1)
        )
        if synced is None:
            synced = await session.scalar(
                select(Identity).where(Identity.source == source, Identity.normalized_name == name)
            )
        if synced is None:
            synced = Identity(
                source=source,
                normalized_name=name,
                kind="user",
                data_class=data_class,
                directory_synced=False,
                observation_count=1,
                last_seen_at=now,
                attributes={"observed_from": "normalized_event", "provider": event.provider},
            )
            session.add(synced)
            await session.flush()
        else:
            synced.observation_count += 1
            synced.last_seen_at = now
        if event.identity_id is None and value == event.identity_name:
            event.identity_id = synced.id
        if event.target_identity_id is None and value == event.target_identity_name:
            event.target_identity_id = synced.id

    if event.asset_name:
        name = _normalized_name(event.asset_name)
        synced_asset = await session.scalar(
            select(Asset)
            .where(Asset.directory_synced.is_(True))
            .where(Asset.normalized_name == name)
            .order_by(Asset.created_at.asc())
            .limit(1)
        )
        if synced_asset is None:
            synced_asset = await session.scalar(
                select(Asset).where(Asset.source == source, Asset.normalized_name == name)
            )
        if synced_asset is None:
            synced_asset = Asset(
                source=source,
                normalized_name=name,
                hostname=event.asset_name,
                asset_type="unknown",
                data_class=data_class,
                directory_synced=False,
                observation_count=1,
                last_seen_at=now,
                attributes={"observed_from": "normalized_event", "provider": event.provider},
            )
            session.add(synced_asset)
            await session.flush()
        else:
            synced_asset.observation_count += 1
            synced_asset.last_seen_at = now
        event.asset_id = synced_asset.id


async def windows_endpoints(session: AsyncSession, *, limit: int) -> WindowsEndpointsResponse:
    assets = (
        await session.scalars(
            select(Asset)
            .where(Asset.asset_type.in_(["workstation", "server", "domain_controller"]))
            .order_by(Asset.normalized_name)
            .limit(limit)
        )
    ).all()
    items: list[WindowsEndpointView] = []
    for asset in assets:
        stats = await session.execute(
            select(func.count(NormalizedEvent.id), func.max(NormalizedEvent.occurred_at)).where(
                NormalizedEvent.asset_id == asset.id
            )
        )
        event_count, last_event_at = stats.one()
        source = await session.scalar(
            select(EventSource).where(EventSource.name == asset.normalized_name)
        )
        health = None
        if source is not None:
            health = await session.scalar(
                select(TelemetryHealth)
                .where(TelemetryHealth.event_source_id == source.id)
                .order_by(TelemetryHealth.checked_at.desc())
                .limit(1)
            )
        items.append(
            WindowsEndpointView(
                asset_id=str(asset.id),
                hostname=asset.hostname or asset.normalized_name,
                source=cast(EntitySource, asset.source),
                data_class=cast(DataClass, asset.data_class),
                last_event_at=last_event_at,
                event_count=int(event_count),
                telemetry_status=health.status if health else None,
            )
        )
    return WindowsEndpointsResponse(
        items=items,
        limitations=[
            "Endpoint rows are derived from synchronized assets and normalized events.",
            "A blank telemetry status means no matching event source has reported health.",
            "No agent liveness is claimed without an authorized live lab.",
        ],
    )


async def entity_by_id(session: AsyncSession, entity_id: uuid.UUID) -> Identity | Asset | None:
    identity = await session.get(Identity, entity_id)
    if identity is not None:
        return identity
    return await session.get(Asset, entity_id)


def entity_summary(row: Identity | Asset) -> dict[str, Any]:
    if isinstance(row, Identity):
        return {"kind": "identity", "id": str(row.id), "name": row.normalized_name}
    return {"kind": "asset", "id": str(row.id), "name": row.normalized_name}
