from __future__ import annotations

import hashlib
import json
import re
from collections import deque
from collections.abc import Collection
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, cast


@dataclass(frozen=True)
class DetectionMatch:
    window_start: datetime
    window_end: datetime
    correlation_values: dict[str, str]
    evidence_ids: list[str]
    summary: dict[str, Any]


@dataclass(frozen=True)
class EngineResult:
    result: str
    reason: str | None
    matches: tuple[DetectionMatch, ...]
    event_count: int
    evidence_count: int


@dataclass(frozen=True)
class _PreparedEvent:
    event: dict[str, Any]
    event_id: str
    occurred_at: datetime


_ScalarValue = str | int | float | bool | None
_TOP_LEVEL_FIELDS = frozenset(
    {
        "id",
        "occurred_at",
        "provider",
        "event_code",
        "action",
        "outcome",
        "identity_name",
        "target_identity_name",
        "asset_name",
        "source_ip",
        "session_ref",
        "mitre_technique",
        "data_class",
    }
)
_ALLOWED_OPS = frozenset({"eq", "in", "present", "absent", "contains"})
_SAFE_ATTRIBUTE_KEY = re.compile(r"[A-Za-z][A-Za-z0-9_-]*")
_FIXTURE_PATH = Path(__file__).with_name("fixtures") / "detection_cases.json"


def field_value(event: dict[str, Any], path: str) -> Any:
    event_value = cast(object, event)
    path_value = cast(object, path)
    if not isinstance(event_value, dict) or not isinstance(path_value, str):
        return None
    event_map = cast(dict[str, Any], event_value)
    if path_value in _TOP_LEVEL_FIELDS:
        return event_map.get(path_value)
    if not path_value.startswith("attributes."):
        return None
    key = path_value.split(".", 1)[1]
    if not _SAFE_ATTRIBUTE_KEY.fullmatch(key):
        return None
    attributes: object = event_map.get("attributes")
    if not isinstance(attributes, dict):
        return None
    return cast(dict[str, Any], attributes).get(key)


def _is_allowed_field(path: object) -> bool:
    if not isinstance(path, str):
        return False
    if path in _TOP_LEVEL_FIELDS:
        return True
    if not path.startswith("attributes."):
        return False
    return bool(_SAFE_ATTRIBUTE_KEY.fullmatch(path.split(".", 1)[1]))


def _is_scalar(value: object) -> bool:
    return value is None or isinstance(value, (str, int, float, bool))


def _is_present(value: object) -> bool:
    if value is None:
        return False
    if isinstance(value, str):
        return bool(value.strip())
    if isinstance(value, (list, tuple, dict, set)):
        return bool(cast(Collection[object], value))
    return True


def _condition_errors(condition: object) -> list[str]:
    if not isinstance(condition, dict):
        return ["invalid_selection"]
    condition_map = cast(dict[str, Any], condition)
    keys: set[str] = set(condition_map)
    group_keys: set[str] = keys & {"all", "any", "not"}
    if group_keys:
        if len(keys) != 1:
            return ["invalid_selection"]
        key = next(iter(group_keys))
        value: object = condition_map[key]
        if key in {"all", "any"}:
            if not isinstance(value, list) or not value:
                return ["invalid_selection"]
            errors: list[str] = []
            for item in cast(list[object], value):
                errors.extend(_condition_errors(item))
            return errors
        if not isinstance(value, dict):
            return ["invalid_selection"]
        return _condition_errors(cast(dict[str, Any], value))
    if not keys or not keys <= {"field", "op", "value", "values"}:
        return ["invalid_selection"]
    errors: list[str] = []
    field: object = condition_map.get("field")
    op: object = condition_map.get("op")
    if not _is_allowed_field(field):
        errors.append("unsupported_field")
    if not isinstance(op, str) or op not in _ALLOWED_OPS:
        errors.append("unsupported_op")
    if op in {"eq", "contains"}:
        if (
            "values" in condition_map
            or "value" not in condition_map
            or not _is_scalar(condition_map["value"])
        ):
            errors.append("invalid_condition_value")
    elif op == "in":
        values: object = condition_map.get("values")
        if (
            "value" in condition_map
            or not isinstance(values, list)
            or not all(_is_scalar(item) for item in cast(list[object], values))
        ):
            errors.append("invalid_condition_value")
    elif op in {"present", "absent"} and ("value" in condition_map or "values" in condition_map):
        errors.append("invalid_condition_value")
    return errors


def validate_definition(definition: dict[str, Any]) -> list[str]:
    definition_value = cast(object, definition)
    if not isinstance(definition_value, dict):
        return ["definition_must_be_mapping"]
    data = cast(dict[str, Any], definition_value)
    errors: list[str] = []
    schema_version: object = data.get("schema_version")
    if type(schema_version) is not int or schema_version != 1:
        errors.append("unsupported_schema_version")
    required_sources: object = data.get("required_sources")
    if (
        not isinstance(required_sources, list)
        or not required_sources
        or not all(
            isinstance(item, str) and item.strip() for item in cast(list[object], required_sources)
        )
    ):
        errors.append("invalid_required_sources")
    required_fields: object = data.get("required_fields")
    if not isinstance(required_fields, list):
        errors.append("invalid_required_fields")
    elif any(not _is_allowed_field(item) for item in cast(list[object], required_fields)):
        errors.append("invalid_required_fields")
        errors.append("unsupported_field")
    errors.extend(_condition_errors(data.get("selection")))
    correlation: object = data.get("correlation")
    if not isinstance(correlation, dict):
        errors.append("invalid_correlation")
    else:
        correlation_map = cast(dict[str, Any], correlation)
        if set(correlation_map) != {"fields"}:
            errors.append("invalid_correlation")
        else:
            fields: object = correlation_map.get("fields")
            if not isinstance(fields, list):
                errors.append("invalid_correlation")
            elif any(not _is_allowed_field(item) for item in cast(list[object], fields)):
                errors.append("unsupported_field")
    window_seconds: object = data.get("window_seconds")
    if type(window_seconds) is not int or window_seconds <= 0:
        errors.append("invalid_window_seconds")
    threshold: object = data.get("threshold")
    if not isinstance(threshold, dict):
        errors.append("invalid_threshold")
    else:
        threshold_map = cast(dict[str, Any], threshold)
        if set(threshold_map) - {"count", "distinct_field", "distinct_min"}:
            errors.append("invalid_threshold")
        count: object = threshold_map.get("count")
        if type(count) is not int or count <= 0:
            errors.append("invalid_threshold_count")
        distinct_field: object = threshold_map.get("distinct_field")
        distinct_min: object = threshold_map.get("distinct_min")
        if (distinct_field is None) != (distinct_min is None):
            errors.append("invalid_threshold")
        if distinct_field is not None and not _is_allowed_field(distinct_field):
            errors.append("unsupported_field")
        if distinct_min is not None and (type(distinct_min) is not int or distinct_min <= 0):
            errors.append("invalid_threshold_distinct_min")
    if "dedupe_bucket_seconds" in data:
        dedupe: object = data["dedupe_bucket_seconds"]
        if type(dedupe) is not int or dedupe <= 0:
            errors.append("invalid_dedupe_bucket_seconds")
    if "suppression_seconds" in data:
        suppression: object = data["suppression_seconds"]
        if type(suppression) is not int or suppression < 0:
            errors.append("invalid_suppression_seconds")
    evidence_fields: object = data.get("evidence_fields")
    if evidence_fields is not None:
        if not isinstance(evidence_fields, list):
            errors.append("invalid_evidence_fields")
        elif any(
            item != "attributes" and not _is_allowed_field(item)
            for item in cast(list[object], evidence_fields)
        ):
            errors.append("unsupported_field")
    return sorted(set(errors))


def _parse_datetime(value: object) -> datetime | None:
    if isinstance(value, datetime):
        parsed = value
    elif isinstance(value, str) and value.strip():
        text = value.strip()
        if text.endswith("Z"):
            text = text[:-1] + "+00:00"
        try:
            parsed = datetime.fromisoformat(text)
        except ValueError:
            return None
    else:
        return None
    if parsed.tzinfo is None:
        return parsed.replace(tzinfo=UTC)
    return parsed.astimezone(UTC)


def _prepare_events(events: list[dict[str, Any]]) -> list[_PreparedEvent]:
    prepared: list[_PreparedEvent] = []
    for item in events:
        raw_event = cast(object, item)
        if not isinstance(raw_event, dict):
            continue
        event = cast(dict[str, Any], raw_event)
        identifier: object = event.get("id")
        if not _is_present(identifier):
            continue
        occurred_at = _parse_datetime(event.get("occurred_at"))
        if occurred_at is None:
            continue
        prepared.append(
            _PreparedEvent(
                event=event,
                event_id=str(identifier).strip(),
                occurred_at=occurred_at,
            )
        )
    return prepared


def _normalize_comparison(value: Any, *, stringify: bool = False) -> Any:
    if value is None:
        return None
    if stringify or isinstance(value, str):
        return str(value).strip().casefold()
    return value


def _field_comparison_value(event: dict[str, Any], field: str) -> Any:
    return _normalize_comparison(field_value(event, field), stringify=field == "source_ip")


def _matches_leaf(event: dict[str, Any], condition: dict[str, Any]) -> bool:
    field = condition["field"]
    op = condition["op"]
    if op == "present":
        return _is_present(field_value(event, field))
    if op == "absent":
        return not _is_present(field_value(event, field))
    actual = _field_comparison_value(event, field)
    if op == "eq":
        return actual == _normalize_comparison(condition["value"], stringify=field == "source_ip")
    if op == "in":
        values = {
            _normalize_comparison(item, stringify=field == "source_ip")
            for item in condition["values"]
        }
        return actual in values
    if op == "contains":
        needle = _normalize_comparison(condition["value"], stringify=True)
        if needle is None or actual is None:
            return False
        if isinstance(actual, (list, tuple, set)):
            return any(
                _normalize_comparison(item, stringify=True) == needle
                for item in cast(Collection[object], actual)
            )
        return needle in _normalize_comparison(actual, stringify=True)
    return False


def _matches_condition(event: dict[str, Any], condition: dict[str, Any]) -> bool:
    if "all" in condition:
        return all(_matches_condition(event, item) for item in condition["all"])
    if "any" in condition:
        return any(_matches_condition(event, item) for item in condition["any"])
    if "not" in condition:
        return not _matches_condition(event, condition["not"])
    return _matches_leaf(event, condition)


def _has_required_fields(event: dict[str, Any], fields: list[str]) -> bool:
    return all(_is_present(field_value(event, field)) for field in fields)


def _correlation_values(
    event: dict[str, Any], fields: list[str]
) -> tuple[tuple[str, ...], dict[str, str]]:
    values: dict[str, str] = {}
    for field in fields:
        value = field_value(event, field)
        values[field] = str(value).strip() if _is_present(value) else f"unknown:{field}"
    key = tuple(values[field] for field in fields) if fields else ("__global__",)
    return key, values


def _distinct_value(event: dict[str, Any], field: str) -> _ScalarValue:
    value: object = field_value(event, field)
    if not _is_present(value):
        return None
    if field == "source_ip" or not _is_scalar(value):
        return str(value).strip().casefold()
    if isinstance(value, str):
        return value.strip().casefold()
    if isinstance(value, (int, float, bool)):
        return value
    return None


def _detect_matches(
    definition: dict[str, Any], selected: list[_PreparedEvent]
) -> tuple[DetectionMatch, ...]:
    window_seconds = definition["window_seconds"]
    threshold = definition["threshold"]
    count_threshold = threshold["count"]
    distinct_field = threshold.get("distinct_field")
    distinct_min = threshold.get("distinct_min")
    correlation_fields = definition["correlation"]["fields"]
    groups: dict[tuple[str, ...], deque[_PreparedEvent]] = {}
    matches: list[DetectionMatch] = []
    for prepared in selected:
        group_key_value, correlation_values = _correlation_values(
            prepared.event, correlation_fields
        )
        window = groups.setdefault(group_key_value, deque())
        window.append(prepared)
        while (
            window
            and (prepared.occurred_at - window[0].occurred_at).total_seconds() > window_seconds
        ):
            window.popleft()
        if len(window) < count_threshold:
            continue
        distinct_count: int | None = None
        if distinct_field is not None:
            values: set[_ScalarValue] = {
                _distinct_value(item.event, distinct_field) for item in window
            }
            values.discard(None)
            distinct_count = len(values)
            if distinct_count < distinct_min:
                continue
        evidence_ids = sorted({item.event_id for item in window})
        summary: dict[str, Any] = {
            "count": len(window),
            "correlation_values": correlation_values,
        }
        if distinct_count is not None:
            summary["distinct_count"] = distinct_count
        matches.append(
            DetectionMatch(
                window_start=window[0].occurred_at,
                window_end=prepared.occurred_at,
                correlation_values=correlation_values,
                evidence_ids=evidence_ids,
                summary=summary,
            )
        )
        window.clear()
    return tuple(matches)


def _not_evaluable(reason: str, event_count: int = 0) -> EngineResult:
    return EngineResult("not_evaluable", reason, (), event_count, 0)


def evaluate_definition(
    definition: dict[str, Any],
    events: list[dict[str, Any]],
    *,
    detected_at: datetime,
) -> EngineResult:
    if validate_definition(definition):
        return _not_evaluable("invalid_definition")
    events_value = cast(object, events)
    if not isinstance(events_value, list) or not events_value:
        return _not_evaluable("no_events_in_range")
    usable = _prepare_events(cast(list[dict[str, Any]], events_value))
    if not usable:
        return _not_evaluable("no_events_in_range")
    sources = {item.strip().casefold() for item in definition["required_sources"]}
    source_events = [
        item for item in usable if str(item.event.get("provider", "")).strip().casefold() in sources
    ]
    if not source_events:
        return _not_evaluable("no_supported_sources")
    candidates = [
        item
        for item in source_events
        if _has_required_fields(item.event, definition["required_fields"])
    ]
    if not candidates:
        return _not_evaluable("missing_required_fields", len(source_events))
    selected = [
        item for item in candidates if _matches_condition(item.event, definition["selection"])
    ]
    selected.sort(key=lambda item: (item.occurred_at, item.event_id))
    matches = _detect_matches(definition, selected)
    evidence_count = sum(len(match.evidence_ids) for match in matches)
    return EngineResult(
        "matched" if matches else "no_match",
        None,
        matches,
        len(source_events),
        evidence_count,
    )


def load_fixture_case(name: str) -> list[dict[str, Any]]:
    cases = cast(dict[str, Any], json.loads(_FIXTURE_PATH.read_text(encoding="utf-8")))
    if name not in cases:
        raise KeyError(name)
    case: object = cases[name]
    if not isinstance(case, list):
        raise ValueError(f"fixture case {name!r} must contain event objects")
    typed_case = cast(list[object], case)
    if not all(isinstance(item, dict) for item in typed_case):
        raise ValueError(f"fixture case {name!r} must contain event objects")
    return [dict(cast(dict[str, Any], item)) for item in typed_case]


def _bucket_start(value: datetime, bucket_seconds: int) -> int:
    parsed = _parse_datetime(value)
    if parsed is None:
        return 0
    return int(parsed.timestamp()) // bucket_seconds * bucket_seconds


def _bucket_settings(definition: dict[str, Any]) -> tuple[int, int]:
    source_value = cast(object, definition)
    source = cast(dict[str, Any], source_value) if isinstance(source_value, dict) else {}
    window: object = source.get("window_seconds")
    window_seconds = window if type(window) is int and window > 0 else 1
    dedupe: object = source.get("dedupe_bucket_seconds")
    dedupe_seconds = dedupe if type(dedupe) is int and dedupe > 0 else window_seconds
    return dedupe_seconds, max(window_seconds, dedupe_seconds) * 2


def _key_payload(
    rule_key: str,
    version: str,
    definition: dict[str, Any],
    match: DetectionMatch,
    *,
    bucket_seconds: int,
    key_type: str,
    include_evidence: bool,
) -> dict[str, Any]:
    source_value = cast(object, definition)
    source = cast(dict[str, Any], source_value) if isinstance(source_value, dict) else {}
    payload: dict[str, Any] = {
        "key_type": key_type,
        "rule_key": rule_key,
        "version": version,
        "definition": {
            "schema_version": source.get("schema_version"),
            "window_seconds": source.get("window_seconds"),
            "dedupe_bucket_seconds": source.get("dedupe_bucket_seconds"),
            "suppression_seconds": source.get("suppression_seconds"),
        },
        "correlation_values": {
            str(key): str(value) for key, value in (match.correlation_values or {}).items()
        },
        "window_bucket": _bucket_start(match.window_start, bucket_seconds),
    }
    if include_evidence:
        payload["evidence_ids"] = sorted(str(item) for item in match.evidence_ids)
    return payload


def _canonical_hash(payload: dict[str, Any]) -> str:
    encoded = json.dumps(
        payload,
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
        default=str,
    ).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


def dedupe_key(
    rule_key: str, version: str, definition: dict[str, Any], match: DetectionMatch
) -> str:
    dedupe_seconds, _ = _bucket_settings(definition)
    return _canonical_hash(
        _key_payload(
            rule_key,
            version,
            definition,
            match,
            bucket_seconds=dedupe_seconds,
            key_type="dedupe",
            include_evidence=True,
        )
    )


def group_key(
    rule_key: str, version: str, definition: dict[str, Any], match: DetectionMatch
) -> str:
    _, group_seconds = _bucket_settings(definition)
    return _canonical_hash(
        _key_payload(
            rule_key,
            version,
            definition,
            match,
            bucket_seconds=group_seconds,
            key_type="group",
            include_evidence=False,
        )
    )
