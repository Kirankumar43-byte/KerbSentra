from __future__ import annotations

import json
from typing import Any

from pydantic import ValidationError

from app.ai.schemas import InvestigationOutput
from app.schemas.analytics import EvidenceRef
from app.services.detections import VALID_MITRE_TECHNIQUES


class AIInvalidOutputError(Exception):
    pass


def validate_investigation_output(
    raw: str | dict[str, Any], evidence_catalog: list[EvidenceRef]
) -> InvestigationOutput:
    if isinstance(raw, str):
        try:
            parsed: Any = json.loads(raw)
        except json.JSONDecodeError as exc:
            raise AIInvalidOutputError("provider returned invalid JSON") from exc
    else:
        parsed = raw
    try:
        output = InvestigationOutput.model_validate(parsed)
    except ValidationError as exc:
        raise AIInvalidOutputError("provider output failed schema validation") from exc

    known_pairs = {(ref.type, ref.id) for ref in evidence_catalog}
    known_ids = {ref.id for ref in evidence_catalog}
    for ref in output.evidence:
        if (ref.type, ref.id) not in known_pairs:
            raise AIInvalidOutputError("evidence reference is not in the request context")
    for mapping in output.mitre_mapping:
        if mapping.technique_id not in VALID_MITRE_TECHNIQUES:
            raise AIInvalidOutputError("MITRE technique is not in the local allowlist")
    for action in output.recommended_actions:
        for reference in action.evidence_refs:
            if reference not in known_ids:
                raise AIInvalidOutputError(
                    "action evidence reference is not in the request context"
                )
    return output
