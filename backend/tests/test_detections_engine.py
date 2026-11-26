from __future__ import annotations

import copy
from datetime import datetime, timedelta
from typing import Any

import pytest

from app.detections import (
    DetectionMatch,
    dedupe_key,
    evaluate_definition,
    field_value,
    group_key,
    load_fixture_case,
    validate_definition,
)

BASE = datetime.fromisoformat("2026-01-20T08:00:00+00:00")
DETECTED_AT = datetime.fromisoformat("2026-01-20T12:00:00+00:00")


def _condition(fields: list[dict[str, Any]]) -> dict[str, Any]:
    return {"all": fields}


def _eq(field: str, value: Any) -> dict[str, Any]:
    return {"field": field, "op": "eq", "value": value}


def _in(field: str, values: list[Any]) -> dict[str, Any]:
    return {"field": field, "op": "in", "values": values}


def _present(field: str) -> dict[str, Any]:
    return {"field": field, "op": "present"}


def _contains(field: str, value: str) -> dict[str, Any]:
    return {"field": field, "op": "contains", "value": value}


def _definition(
    *,
    providers: list[str],
    selection: dict[str, Any],
    required_fields: list[str],
    correlation_fields: list[str],
    window_seconds: int,
    count: int,
    distinct_field: str | None = None,
    distinct_min: int | None = None,
    dedupe_bucket_seconds: int | None = None,
    suppression_seconds: int = 900,
) -> dict[str, Any]:
    return {
        "schema_version": 1,
        "required_sources": providers,
        "required_fields": required_fields,
        "selection": selection,
        "correlation": {"fields": correlation_fields},
        "window_seconds": window_seconds,
        "threshold": {
            "count": count,
            "distinct_field": distinct_field,
            "distinct_min": distinct_min,
        },
        "dedupe_bucket_seconds": dedupe_bucket_seconds or window_seconds,
        "suppression_seconds": suppression_seconds,
        "evidence_fields": [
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
            "attributes",
        ],
    }


DEFINITIONS: dict[str, dict[str, Any]] = {
    "KS-WIN-001": _definition(
        providers=["security"],
        selection=_condition(
            [
                _eq("action", "logon_failed"),
                _eq("outcome", "failure"),
                _present("identity_name"),
            ]
        ),
        required_fields=["action", "outcome", "identity_name"],
        correlation_fields=["identity_name"],
        window_seconds=300,
        count=5,
    ),
    "KS-WIN-002": _definition(
        providers=["security"],
        selection=_condition(
            [
                _eq("action", "logon_failed"),
                _eq("outcome", "failure"),
                _present("source_ip"),
                _present("identity_name"),
            ]
        ),
        required_fields=["action", "outcome", "source_ip", "identity_name"],
        correlation_fields=["source_ip"],
        window_seconds=600,
        count=5,
        distinct_field="identity_name",
        distinct_min=5,
    ),
    "KS-WIN-003": _definition(
        providers=["security"],
        selection=_condition([_eq("action", "account_locked"), _present("identity_name")]),
        required_fields=["action", "identity_name"],
        correlation_fields=["identity_name"],
        window_seconds=900,
        count=2,
    ),
    "KS-WIN-004": _definition(
        providers=["security"],
        selection=_condition([_eq("action", "user_account_created"), _present("asset_name")]),
        required_fields=["action", "asset_name"],
        correlation_fields=["asset_name"],
        window_seconds=600,
        count=2,
    ),
    "KS-WIN-005": _definition(
        providers=["security"],
        selection=_condition(
            [
                _in("action", ["member_added_to_group", "member_added_to_universal_group"]),
                _present("target_identity_name"),
            ]
        ),
        required_fields=["action", "target_identity_name"],
        correlation_fields=["target_identity_name"],
        window_seconds=900,
        count=2,
    ),
    "KS-WIN-006": _definition(
        providers=["security"],
        selection=_condition(
            [
                _in("action", ["special_privilege_assigned", "explicit_credential_logon"]),
                _present("identity_name"),
            ]
        ),
        required_fields=["action", "identity_name"],
        correlation_fields=["identity_name"],
        window_seconds=600,
        count=2,
        distinct_field="action",
        distinct_min=2,
    ),
    "KS-WIN-007": _definition(
        providers=["security"],
        selection=_condition(
            [
                _in(
                    "action",
                    [
                        "kerberos_ticket_requested",
                        "kerberos_service_ticket_requested",
                        "kerberos_preauthentication_failed",
                    ],
                ),
                _present("identity_name"),
            ]
        ),
        required_fields=["action", "identity_name"],
        correlation_fields=["identity_name"],
        window_seconds=900,
        count=3,
        distinct_field="action",
        distinct_min=2,
    ),
    "KS-WIN-008": _definition(
        providers=["sysmon"],
        selection=_condition(
            [
                _eq("action", "process_created"),
                _contains("attributes.command_line", "powershell"),
            ]
        ),
        required_fields=["action", "attributes.command_line", "asset_name"],
        correlation_fields=["asset_name"],
        window_seconds=600,
        count=1,
    ),
    "KS-WIN-009": _definition(
        providers=["security", "sysmon"],
        selection=_condition(
            [
                _in("action", ["logon", "explicit_credential_logon", "network_connection"]),
                _present("source_ip"),
                _present("asset_name"),
            ]
        ),
        required_fields=["action", "source_ip", "asset_name"],
        correlation_fields=["source_ip"],
        window_seconds=900,
        count=3,
        distinct_field="asset_name",
        distinct_min=3,
    ),
    "KS-WIN-010": _definition(
        providers=["security"],
        selection=_condition(
            [
                _eq("action", "logon"),
                _eq("outcome", "success"),
                _present("source_ip"),
                _present("identity_name"),
            ]
        ),
        required_fields=["action", "outcome", "source_ip", "identity_name"],
        correlation_fields=["identity_name"],
        window_seconds=3600,
        count=3,
        distinct_field="source_ip",
        distinct_min=3,
    ),
    "KS-WIN-011": _definition(
        providers=["security"],
        selection=_condition(
            [
                _in("action", ["logon_failed", "ntlm_authentication"]),
                _contains("attributes.Status", "0xc0000072"),
                _present("identity_name"),
            ]
        ),
        required_fields=["action", "attributes.Status", "identity_name"],
        correlation_fields=["identity_name"],
        window_seconds=600,
        count=1,
    ),
    "KS-WIN-012": _definition(
        providers=["security", "sysmon"],
        selection=_condition(
            [
                _in(
                    "action",
                    [
                        "registry_key_created",
                        "registry_value_set",
                        "user_account_disabled",
                        "local_group_created",
                    ],
                ),
                _present("asset_name"),
            ]
        ),
        required_fields=["action", "asset_name"],
        correlation_fields=["asset_name"],
        window_seconds=900,
        count=2,
    ),
}


FIXTURE_EXPECTATIONS: dict[str, dict[str, bool]] = {
    "KS-WIN-001.positive": {"alert": True},
    "KS-WIN-001.negative": {"alert": False},
    "KS-WIN-001.boundary": {"alert": False},
    "KS-WIN-001.duplicate": {"alert": True},
    "KS-WIN-002.positive": {"alert": True},
    "KS-WIN-002.negative": {"alert": False},
    "KS-WIN-002.out_of_order": {"alert": True},
    "KS-WIN-003.positive": {"alert": True},
    "KS-WIN-003.negative": {"alert": False},
    "KS-WIN-003.missing_field": {"not_evaluable": True},
    "KS-WIN-004.positive": {"alert": True},
    "KS-WIN-004.negative": {"alert": False},
    "KS-WIN-004.malformed": {"ignored": True},
    "KS-WIN-005.positive": {"alert": True},
    "KS-WIN-005.negative": {"alert": False},
    "KS-WIN-006.positive": {"alert": True},
    "KS-WIN-006.negative": {"alert": False},
    "KS-WIN-007.positive": {"alert": True},
    "KS-WIN-007.negative": {"alert": False},
    "KS-WIN-007.timezone": {"alert": True},
    "KS-WIN-008.positive": {"alert": True},
    "KS-WIN-008.negative": {"alert": False},
    "KS-WIN-009.positive": {"alert": True},
    "KS-WIN-009.negative": {"alert": False},
    "KS-WIN-010.positive": {"alert": True},
    "KS-WIN-010.negative": {"alert": False},
    "KS-WIN-010.clock_skew": {"alert": True},
    "KS-WIN-011.positive": {"alert": True},
    "KS-WIN-011.negative": {"alert": False},
    "KS-WIN-012.positive": {"alert": True},
    "KS-WIN-012.negative": {"alert": False},
}


def _event(
    event_id: str,
    occurred_at: datetime,
    *,
    provider: str = "security",
    event_code: str = "4625",
    action: str = "logon_failed",
    outcome: str = "failure",
    identity_name: str | None = None,
    target_identity_name: str | None = None,
    asset_name: str | None = None,
    source_ip: str | None = None,
    attributes: dict[str, Any] | None = None,
) -> dict[str, Any]:
    return {
        "id": event_id,
        "occurred_at": occurred_at.isoformat(),
        "provider": provider,
        "event_code": event_code,
        "action": action,
        "outcome": outcome,
        "identity_name": identity_name,
        "target_identity_name": target_identity_name,
        "asset_name": asset_name,
        "source_ip": source_ip,
        "session_ref": None,
        "mitre_technique": None,
        "data_class": "synthetic_fixture",
        "attributes": attributes or {},
    }


def _small_definition(
    selection: dict[str, Any],
    *,
    count: int = 1,
    window_seconds: int = 180,
    required_fields: list[str] | None = None,
    correlation_fields: list[str] | None = None,
    distinct_field: str | None = None,
    distinct_min: int | None = None,
    dedupe_bucket_seconds: int | None = None,
) -> dict[str, Any]:
    return _definition(
        providers=["security"],
        selection=selection,
        required_fields=required_fields or [],
        correlation_fields=correlation_fields or [],
        window_seconds=window_seconds,
        count=count,
        distinct_field=distinct_field,
        distinct_min=distinct_min,
        dedupe_bucket_seconds=dedupe_bucket_seconds,
    )


def test_validate_definition_rejects_unknown_op_and_field() -> None:
    definition = _small_definition({"field": "unknown_field", "op": "matches", "value": "value"})
    errors = validate_definition(definition)
    assert "unsupported_op" in errors
    assert "unsupported_field" in errors


def test_field_value_reads_only_allowed_paths() -> None:
    event = _event(
        "field-value",
        BASE,
        identity_name="Alice",
        attributes={"command_line": "powershell.exe", "__class__": "unsafe"},
    )
    assert field_value(event, "identity_name") == "Alice"
    assert field_value(event, "attributes.command_line") == "powershell.exe"
    assert field_value(event, "attributes.__class__") is None
    assert field_value(event, "attributes.command_line.extra") is None


@pytest.mark.parametrize(
    ("selection", "expected"),
    [
        ({"field": "action", "op": "eq", "value": "LOGON_FAILED"}, True),
        ({"field": "action", "op": "eq", "value": "logon"}, False),
        ({"field": "action", "op": "in", "values": ["login", "LOGON_FAILED"]}, True),
        ({"field": "identity_name", "op": "present"}, True),
        ({"field": "session_ref", "op": "absent"}, True),
        ({"field": "attributes.command_line", "op": "contains", "value": "PowerShell"}, True),
    ],
)
def test_leaf_condition_ops(selection: dict[str, Any], expected: bool) -> None:
    event = _event(
        "leaf-op",
        BASE,
        identity_name="Alice",
        attributes={"command_line": "C:\\Windows\\System32\\powershell.exe"},
    )
    definition = _small_definition(selection)
    result = evaluate_definition(definition, [event], detected_at=DETECTED_AT)
    assert (result.result == "matched") is expected


def test_nested_all_any_not_condition() -> None:
    selection = {
        "all": [
            {
                "any": [
                    {"field": "action", "op": "eq", "value": "logon_failed"},
                    {"field": "action", "op": "eq", "value": "ntlm_authentication"},
                ]
            },
            {"not": {"field": "outcome", "op": "eq", "value": "success"}},
        ]
    }
    event = _event("nested", BASE, identity_name="Alice")
    result = evaluate_definition(_small_definition(selection), [event], detected_at=DETECTED_AT)
    assert result.result == "matched"
    assert result.evidence_count == 1


def test_count_threshold() -> None:
    definition = _small_definition(
        {"field": "action", "op": "eq", "value": "logon_failed"},
        count=3,
        required_fields=["action", "identity_name"],
        correlation_fields=["identity_name"],
    )
    events = [
        _event("count-1", BASE, identity_name="Alice"),
        _event("count-2", BASE + timedelta(minutes=1), identity_name="Alice"),
    ]
    assert evaluate_definition(definition, events, detected_at=DETECTED_AT).result == "no_match"
    events.append(_event("count-3", BASE + timedelta(minutes=2), identity_name="Alice"))
    result = evaluate_definition(definition, events, detected_at=DETECTED_AT)
    assert result.result == "matched"
    assert result.matches[0].summary["count"] == 3
    assert result.evidence_count == 3


def test_distinct_threshold() -> None:
    definition = _small_definition(
        _condition(
            [
                _eq("action", "logon_failed"),
                _present("source_ip"),
                _present("identity_name"),
            ]
        ),
        count=3,
        required_fields=["action", "source_ip", "identity_name"],
        correlation_fields=["source_ip"],
        distinct_field="identity_name",
        distinct_min=2,
    )
    events = [
        _event("distinct-1", BASE, identity_name="Alice", source_ip="198.51.100.10"),
        _event(
            "distinct-2",
            BASE + timedelta(minutes=1),
            identity_name="Alice",
            source_ip="198.51.100.10",
        ),
        _event(
            "distinct-3",
            BASE + timedelta(minutes=2),
            identity_name="Alice",
            source_ip="198.51.100.10",
        ),
    ]
    assert evaluate_definition(definition, events, detected_at=DETECTED_AT).result == "no_match"
    events[2]["identity_name"] = "Bob"
    result = evaluate_definition(definition, events, detected_at=DETECTED_AT)
    assert result.result == "matched"
    assert result.matches[0].summary["distinct_count"] == 2


def test_window_boundary_is_inclusive() -> None:
    definition = _small_definition(
        {"field": "action", "op": "eq", "value": "logon_failed"},
        count=2,
        required_fields=["action", "identity_name"],
        correlation_fields=["identity_name"],
        window_seconds=300,
    )
    boundary = [
        _event("boundary-1", BASE, identity_name="Alice"),
        _event("boundary-2", BASE + timedelta(seconds=300), identity_name="Alice"),
    ]
    beyond = [
        boundary[0],
        _event("boundary-3", BASE + timedelta(seconds=301), identity_name="Alice"),
    ]
    assert evaluate_definition(definition, boundary, detected_at=DETECTED_AT).result == "matched"
    assert evaluate_definition(definition, beyond, detected_at=DETECTED_AT).result == "no_match"


def test_duplicate_evidence_produces_one_alert() -> None:
    definition = _small_definition(
        {"field": "action", "op": "eq", "value": "logon_failed"},
        count=3,
        required_fields=["action", "identity_name"],
        correlation_fields=["identity_name"],
    )
    events = [
        _event("duplicate-id", BASE + timedelta(seconds=offset), identity_name="Alice")
        for offset in (0, 10, 20)
    ]
    events.append(_event("other-id", BASE + timedelta(seconds=30), identity_name="Alice"))
    result = evaluate_definition(definition, events, detected_at=DETECTED_AT)
    assert result.result == "matched"
    assert len(result.matches) == 1
    assert result.matches[0].evidence_ids == ["duplicate-id"]
    assert result.matches[0].summary["count"] == 3
    assert result.evidence_count == 1


def test_out_of_order_input_is_sorted_before_detection() -> None:
    definition = _small_definition(
        {"field": "action", "op": "eq", "value": "logon_failed"},
        count=3,
        required_fields=["action", "identity_name"],
        correlation_fields=["identity_name"],
    )
    events = [
        _event("order-3", BASE + timedelta(minutes=2), identity_name="Alice"),
        _event("order-1", BASE, identity_name="Alice"),
        _event("order-2", BASE + timedelta(minutes=1), identity_name="Alice"),
    ]
    result = evaluate_definition(definition, events, detected_at=DETECTED_AT)
    assert result.result == "matched"
    assert result.matches[0].window_start == BASE
    assert result.matches[0].window_end == BASE + timedelta(minutes=2)
    assert result.matches[0].evidence_ids == ["order-1", "order-2", "order-3"]


def test_missing_required_fields_is_not_evaluable() -> None:
    definition = _small_definition(
        {"field": "action", "op": "eq", "value": "logon_failed"},
        required_fields=["action", "identity_name"],
        correlation_fields=["identity_name"],
    )
    events = [
        _event("missing-1", BASE),
        _event("missing-2", BASE + timedelta(minutes=1), identity_name=""),
    ]
    result = evaluate_definition(definition, events, detected_at=DETECTED_AT)
    assert result.result == "not_evaluable"
    assert result.reason == "missing_required_fields"
    assert result.event_count == 2


def test_no_supported_sources_is_not_evaluable() -> None:
    definition = _small_definition(
        {"field": "action", "op": "eq", "value": "logon_failed"},
        required_fields=["action", "identity_name"],
        correlation_fields=["identity_name"],
    )
    event = _event(
        "wazuh-event",
        BASE,
        provider="wazuh",
        event_code="1001",
        identity_name="Alice",
    )
    result = evaluate_definition(definition, [event], detected_at=DETECTED_AT)
    assert result.result == "not_evaluable"
    assert result.reason == "no_supported_sources"


def test_dedupe_and_group_keys_are_stable_and_scoped() -> None:
    definition = _small_definition(
        {"field": "action", "op": "eq", "value": "logon_failed"},
        window_seconds=300,
        dedupe_bucket_seconds=300,
    )
    match = DetectionMatch(
        window_start=datetime.fromisoformat("2026-01-20T08:00:10+00:00"),
        window_end=datetime.fromisoformat("2026-01-20T08:04:10+00:00"),
        correlation_values={"identity_name": "Alice"},
        evidence_ids=["e3", "e1", "e2"],
        summary={"count": 3},
    )
    reordered = DetectionMatch(
        window_start=match.window_start,
        window_end=match.window_end,
        correlation_values={"identity_name": "Alice"},
        evidence_ids=["e2", "e3", "e1"],
        summary={"count": 3},
    )
    first = dedupe_key("KS-WIN-001", "1.0.0", definition, match)
    assert first == dedupe_key("KS-WIN-001", "1.0.0", definition, reordered)
    assert len(first) == 64
    assert group_key("KS-WIN-001", "1.0.0", definition, match) == group_key(
        "KS-WIN-001", "1.0.0", definition, reordered
    )
    different_evidence = DetectionMatch(
        window_start=match.window_start,
        window_end=match.window_end,
        correlation_values={"identity_name": "Alice"},
        evidence_ids=["e1", "e2", "e4"],
        summary={"count": 3},
    )
    assert first != dedupe_key("KS-WIN-001", "1.0.0", definition, different_evidence)
    assert group_key("KS-WIN-001", "1.0.0", definition, match) == group_key(
        "KS-WIN-001", "1.0.0", definition, different_evidence
    )
    later = DetectionMatch(
        window_start=datetime.fromisoformat("2026-01-20T08:20:10+00:00"),
        window_end=datetime.fromisoformat("2026-01-20T08:24:10+00:00"),
        correlation_values={"identity_name": "Alice"},
        evidence_ids=["e1", "e2", "e3"],
        summary={"count": 3},
    )
    assert group_key("KS-WIN-001", "1.0.0", definition, match) != group_key(
        "KS-WIN-001", "1.0.0", definition, later
    )


def test_fixture_registry_contains_31_cases() -> None:
    assert len(FIXTURE_EXPECTATIONS) == 31


@pytest.mark.parametrize(("name", "expectation"), sorted(FIXTURE_EXPECTATIONS.items()))
def test_fixture_cases_match_seeded_definitions(name: str, expectation: dict[str, bool]) -> None:
    events = load_fixture_case(name)
    assert events
    assert all(event.get("data_class") == "synthetic_fixture" for event in events)
    definition = copy.deepcopy(DEFINITIONS[name.split(".", 1)[0]])
    assert validate_definition(definition) == []
    result = evaluate_definition(definition, events, detected_at=DETECTED_AT)
    if expectation.get("alert") is True:
        assert result.result == "matched"
        assert result.matches
    if expectation.get("alert") is False:
        assert result.result == "no_match"
        assert result.reason is None
        assert not result.matches
    if expectation.get("not_evaluable") is True:
        assert result.result == "not_evaluable"
        assert result.reason == "missing_required_fields"
    if expectation.get("ignored") is True:
        assert result.result != "matched"
        assert result.event_count == sum(
            1 for event in events if event.get("id") and event.get("occurred_at")
        )
