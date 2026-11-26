from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from pydantic import ValidationError

from app.core.errors import AppError
from app.schemas.entities import DirectorySnapshot
from app.services.integrations.base import fixture_limit_error

_FIXTURE_PATH = (
    Path(__file__).resolve().parents[2] / "fixtures/integrations/directory_snapshot.json"
)


class DirectoryFixtureAdapter:
    kind = "directory"

    def _load(self) -> DirectorySnapshot:
        try:
            payload = json.loads(_FIXTURE_PATH.read_text(encoding="utf-8"))
            return DirectorySnapshot.model_validate(payload)
        except (OSError, json.JSONDecodeError, ValidationError) as exc:
            raise AppError(
                503, "integrations.fixture_invalid", "directory fixture is unavailable or invalid"
            ) from exc

    def validate(self) -> dict[str, Any]:
        snapshot = self._load()
        return {
            "fixture_path": "app/fixtures/integrations/directory_snapshot.json",
            "identity_count": len(snapshot.identities),
            "asset_count": len(snapshot.assets),
            "data_class": snapshot.data_class,
            "live_directory_checked": False,
        }

    def fetch(self, source_name: str | None = None) -> DirectorySnapshot:
        snapshot = self._load()
        if len(snapshot.identities) > 5_000 or len(snapshot.assets) > 5_000:
            raise fixture_limit_error(5_000, "directory fixture")
        return snapshot


class DirectoryLiveAdapter:
    kind = "directory"

    def validate(self) -> dict[str, Any]:
        raise AppError(
            501,
            "integrations.live_unverified",
            "live directory integration is not verified in this build",
        )

    def fetch(self, source_name: str | None = None) -> Any:
        raise AppError(
            501,
            "integrations.live_unverified",
            "live directory integration is not verified in this build",
        )
