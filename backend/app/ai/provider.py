from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Protocol

from app.ai.schemas import InvestigationOutput
from app.schemas.analytics import EvidenceRef


@dataclass(frozen=True)
class AIProviderRequest:
    system: str
    payload: dict[str, Any]


class AIProvider(Protocol):
    async def generate(self, request: AIProviderRequest) -> str:
        raise NotImplementedError


class AIProviderUnavailableError(Exception):
    pass


def serialize_output(output: InvestigationOutput) -> dict[str, Any]:
    return output.model_dump(mode="json")


__all__ = [
    "AIProvider",
    "AIProviderRequest",
    "AIProviderUnavailableError",
    "EvidenceRef",
    "serialize_output",
]
