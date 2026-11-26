from __future__ import annotations

from typing import Any, Protocol

from app.core.errors import AppError
from app.schemas.integrations import IntegrationKind


class IntegrationAdapter(Protocol):
    kind: IntegrationKind

    def validate(self) -> dict[str, Any]: ...

    def fetch(self, source_name: str | None = None) -> Any: ...


def fixture_limit_error(limit: int, kind: str) -> AppError:
    return AppError(413, "integrations.fixture_too_large", f"{kind} exceeds the configured limit")
