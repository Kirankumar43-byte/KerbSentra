from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

EntitySource = Literal["active_directory", "windows_event", "sysmon", "wazuh", "event_observation"]
IdentityKind = Literal["user", "privileged_user", "service_account", "computer", "decoy"]
AssetType = Literal["workstation", "server", "domain_controller", "unknown"]
Criticality = Literal["unknown", "low", "medium", "high", "critical"]
DataClass = Literal["lab_live", "synthetic_fixture", "demo"]


class IdentityView(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    source: EntitySource
    kind: IdentityKind
    object_guid: str | None
    normalized_name: str
    sam_account_name: str | None
    user_principal_name: str | None
    sid: str | None
    display_name: str | None
    email: str | None
    enabled: bool | None
    privilege_tier: str | None
    last_logon_at: datetime | None
    password_last_set_at: datetime | None
    when_created: datetime | None
    data_class: DataClass
    directory_synced: bool
    last_seen_at: datetime | None
    observation_count: int


class AssetView(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    source: EntitySource
    asset_type: AssetType
    object_guid: str | None
    normalized_name: str
    hostname: str | None
    fqdn: str | None
    ip_addresses: list[str]
    operating_system: str | None
    domain: str | None
    criticality: Criticality
    data_class: DataClass
    directory_synced: bool
    last_seen_at: datetime | None
    observation_count: int


class IdentityListResponse(BaseModel):
    items: list[IdentityView]
    next_cursor: str | None = None


class AssetListResponse(BaseModel):
    items: list[AssetView]
    next_cursor: str | None = None


class WindowsEndpointView(BaseModel):
    asset_id: str
    hostname: str
    source: EntitySource
    data_class: DataClass
    last_event_at: datetime | None
    event_count: int
    telemetry_status: str | None


class WindowsEndpointsResponse(BaseModel):
    items: list[WindowsEndpointView]
    limitations: list[str]


class DirectoryIdentityInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    object_guid: str = Field(min_length=1, max_length=128)
    normalized_name: str = Field(min_length=1, max_length=256)
    sam_account_name: str | None = Field(default=None, max_length=128)
    user_principal_name: str | None = Field(default=None, max_length=320)
    sid: str | None = Field(default=None, max_length=128)
    display_name: str | None = Field(default=None, max_length=256)
    email: str | None = Field(default=None, max_length=320)
    kind: IdentityKind = "user"
    enabled: bool | None = None
    privilege_tier: str | None = Field(default=None, max_length=32)
    last_logon_at: datetime | None = None
    password_last_set_at: datetime | None = None
    when_created: datetime | None = None
    attributes: dict[str, object] = Field(default_factory=dict)


class DirectoryAssetInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    object_guid: str = Field(min_length=1, max_length=128)
    normalized_name: str = Field(min_length=1, max_length=256)
    hostname: str | None = Field(default=None, max_length=256)
    fqdn: str | None = Field(default=None, max_length=320)
    ip_addresses: list[str] = Field(default_factory=list, max_length=30)
    operating_system: str | None = Field(default=None, max_length=256)
    domain: str | None = Field(default=None, max_length=256)
    asset_type: AssetType = "unknown"
    criticality: Criticality = "unknown"
    attributes: dict[str, object] = Field(default_factory=dict)


class DirectorySnapshot(BaseModel):
    model_config = ConfigDict(extra="forbid")

    data_class: DataClass
    identities: list[DirectoryIdentityInput] = Field(
        default_factory=list[DirectoryIdentityInput], max_length=5_000
    )
    assets: list[DirectoryAssetInput] = Field(
        default_factory=list[DirectoryAssetInput], max_length=5_000
    )
