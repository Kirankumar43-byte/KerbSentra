from __future__ import annotations

import json
from datetime import timedelta
from pathlib import Path
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, ValidationError

from app.core.config import Settings, get_settings
from app.core.errors import AppError
from app.core.time import utc_now
from app.schemas.ingestion import IngestionBatchRequest
from app.services.integrations.base import fixture_limit_error

settings = get_settings()
_FIXTURE_PATH = Path(__file__).resolve().parents[2] / "fixtures/integrations/wazuh_alerts.json"


class WazuhFixtureEvent(BaseModel):
    model_config = ConfigDict(extra="forbid")

    offset_seconds: int = Field(ge=0, le=86_400)
    event: dict[str, Any]


class WazuhFixtureBatch(BaseModel):
    model_config = ConfigDict(extra="forbid")

    source_type: Literal["wazuh"]
    data_class: Literal["synthetic_fixture"]
    events: list[WazuhFixtureEvent] = Field(min_length=1)


class WazuhFixtureAdapter:
    kind = "wazuh"

    def _load(self) -> WazuhFixtureBatch:
        try:
            payload = json.loads(_FIXTURE_PATH.read_text(encoding="utf-8"))
            return WazuhFixtureBatch.model_validate(payload)
        except (OSError, json.JSONDecodeError, ValidationError) as exc:
            raise AppError(
                503, "integrations.fixture_invalid", "Wazuh fixture is unavailable or invalid"
            ) from exc

    def validate(self) -> dict[str, Any]:
        payload = self._load()
        if len(payload.events) > settings.wazuh_max_events_per_poll:
            raise fixture_limit_error(settings.wazuh_max_events_per_poll, "Wazuh fixture")
        detail: dict[str, Any] = {
            "fixture_path": "app/fixtures/integrations/wazuh_alerts.json",
            "event_count": len(payload.events),
            "data_class": payload.data_class,
            "source_type": payload.source_type,
            "live_manager_checked": False,
        }
        return detail

    def build_batch(self, source_name: str | None = None) -> IngestionBatchRequest:
        payload = self._load()
        if len(payload.events) > settings.wazuh_max_events_per_poll:
            raise fixture_limit_error(settings.wazuh_max_events_per_poll, "Wazuh fixture")
        now = utc_now()
        anchor = now.replace(hour=12, minute=0, second=0, microsecond=0)
        day = now.date().isoformat()
        envelopes: list[dict[str, Any]] = []
        for item in payload.events:
            envelope: dict[str, Any] = dict(item.event)
            event_id = str(envelope.get("event_id", "fixture"))
            envelope["idempotency_key"] = f"{event_id}-{day}"
            envelope["recorded_at"] = (anchor - timedelta(seconds=item.offset_seconds)).isoformat()
            envelopes.append(envelope)
        try:
            return IngestionBatchRequest.model_validate(
                {
                    "source_name": source_name or "fixture-wazuh-lab",
                    "source_type": "wazuh",
                    "data_class": "synthetic_fixture",
                    "events": envelopes,
                }
            )
        except ValidationError as exc:
            raise AppError(
                503, "integrations.fixture_invalid", "Wazuh fixture envelope is invalid"
            ) from exc

    def fetch(self, source_name: str | None = None) -> IngestionBatchRequest:
        return self.build_batch(source_name)


class WazuhLiveAdapter:
    kind = "wazuh"

    def __init__(self, settings_: Settings | None = None) -> None:
        self.settings = settings_

    def validate(self) -> dict[str, Any]:
        raise AppError(
            501,
            "integrations.live_unverified",
            "live Wazuh integration is not verified in this build",
        )

    def fetch(self, source_name: str | None = None) -> Any:
        raise AppError(
            501,
            "integrations.live_unverified",
            "live Wazuh integration is not verified in this build",
        )
