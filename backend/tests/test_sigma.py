from __future__ import annotations

import hashlib

import pytest

from app.detections.engine import validate_definition
from app.services.sigma import SigmaValidation, validate_sigma


def _rule(
    detection: list[str],
    *,
    level: str = "high",
    tags: list[str] | None = None,
    logsource: list[str] | None = None,
    extra: list[str] | None = None,
) -> str:
    lines = [
        "title: Sigma test rule",
        "id: sigma-test-001",
        "description: Test Sigma conversion",
        "status: test",
        f"level: {level}",
        "author: Test Author",
        "references:",
        "  - https://example.invalid/rules/sigma-test-001",
    ]
    if tags is not None:
        lines.append("tags:")
        lines.extend(f"  - {tag}" for tag in tags)
    if logsource is None:
        logsource = ["  product: windows", "  service: security"]
    lines.append("logsource:")
    lines.extend(logsource)
    lines.append("detection:")
    lines.extend(detection)
    lines.extend(extra or [])
    return "\n".join(lines) + "\n"


def _valid(text: str) -> SigmaValidation:
    result = validate_sigma(text)
    assert result.valid, result.errors
    assert result.errors == []
    assert result.source_type == "sigma"
    assert validate_definition(result.definition) == []
    return result


def test_windows_4624_rule_converts_to_engine_definition() -> None:
    result = _valid(
        _rule(
            [
                "  selection:",
                "    EventID: 4624",
                "    TargetUserName: Administrator",
                "  condition: selection",
            ]
        )
    )
    assert result.severity == "high"
    assert result.required_sources == ["security"]
    assert result.required_fields == ["event_code", "identity_name"]
    assert result.definition["schema_version"] == 1
    assert result.definition["selection"] == {
        "all": [
            {"field": "event_code", "op": "eq", "value": 4624},
            {"field": "identity_name", "op": "eq", "value": "Administrator"},
        ]
    }
    assert result.definition["correlation"] == {"fields": ["identity_name"]}
    assert result.definition["threshold"] == {"count": 1}
    assert result.definition["window_seconds"] == 600
    assert result.definition["dedupe_bucket_seconds"] == 600
    assert result.definition["suppression_seconds"] == 900
    assert result.definition["evidence_fields"][-1] == "attributes"


def test_and_or_not_conditions_convert() -> None:
    result = _valid(
        _rule(
            [
                "  selection1:",
                "    EventID: 4625",
                "  selection2:",
                "    TargetUserName: Alice",
                "  selection3:",
                "    Computer: HOST-1",
                "  condition: selection1 and selection2 and not selection3",
            ]
        )
    )
    selection = result.definition["selection"]
    assert list(selection) == ["all"]
    assert {"field": "event_code", "op": "eq", "value": 4625} in selection["all"]
    assert {"field": "identity_name", "op": "eq", "value": "Alice"} in selection["all"]
    assert any("not" in item for item in selection["all"] if isinstance(item, dict))
    assert set(result.required_fields) == {"event_code", "identity_name", "asset_name"}


def test_wildcard_and_them_conditions_convert() -> None:
    detections = [
        "  selection_one:",
        "    EventID: 4624",
        "  selection_two:",
        "    TargetUserName: Alice",
        "  filter:",
        "    Computer: IGNORED",
    ]
    first = _valid(_rule(detections + ["  condition: 1 of selection*"]))
    assert "any" in first.definition["selection"]
    assert "asset_name" not in first.required_fields
    second = _valid(_rule(detections + ["  condition: all of them"]))
    assert "all" in second.definition["selection"]
    assert "asset_name" in second.required_fields


def test_scalar_and_list_values_convert_to_eq_and_in() -> None:
    result = _valid(
        _rule(
            [
                "  scalar:",
                "    EventID: 4624",
                "  listed:",
                "    TargetUserName:",
                "      - Alice",
                "      - Bob",
                "  condition: scalar or listed",
            ]
        )
    )
    selection = result.definition["selection"]
    assert "any" in selection
    leaves = {item["field"]: item for item in selection["any"]}
    assert leaves["event_code"] == {"field": "event_code", "op": "eq", "value": 4624}
    assert leaves["identity_name"] == {
        "field": "identity_name",
        "op": "in",
        "values": ["Alice", "Bob"],
    }


@pytest.mark.parametrize(
    ("logsource", "expected", "error"),
    [
        (["  product: windows", "  service: security"], ["security"], None),
        (["  product: windows", "  service: sysmon"], ["sysmon"], None),
        (["  product: windows", "  category: process_creation"], ["sysmon"], None),
        (["  product: linux", "  service: security"], [], "sigma.unsupported_logsource"),
        ([], [], "sigma.unsupported_logsource"),
    ],
)
def test_logsource_mapping(logsource: list[str], expected: list[str], error: str | None) -> None:
    result = validate_sigma(
        _rule(
            ["  selection:", "    EventID: 4624", "  condition: selection"],
            logsource=logsource,
        )
    )
    if error is not None:
        assert not result.valid
        assert error in result.errors
    else:
        assert result.valid, result.errors
        assert result.required_sources == expected


def test_known_mitre_tags_are_mapped() -> None:
    result = _valid(
        _rule(
            ["  selection:", "    EventID: 4624", "  condition: selection"],
            tags=["attack.t1110", "attack.T1110.003", "attack.t1558", "sigma"],
        )
    )
    assert result.mitre_techniques == [
        {"id": "T1110", "name": "Brute Force"},
        {"id": "T1110.003", "name": "Password Spraying"},
        {"id": "T1558", "name": "Steal or Forge Kerberos Tickets"},
    ]


def test_unknown_attack_tag_is_rejected() -> None:
    result = validate_sigma(
        _rule(
            ["  selection:", "    EventID: 4624", "  condition: selection"],
            tags=["attack.t9999"],
        )
    )
    assert not result.valid
    assert "sigma.unsupported_mitre" in result.errors


def test_provenance_and_hash_are_preserved() -> None:
    raw = _rule(
        ["  selection:", "    EventID: 4624", "  condition: selection"],
        level="critical",
        extra=["x-kerbsentra-importer: test-suite"],
    )
    result = _valid(raw)
    assert result.raw == raw
    assert result.sha256 == hashlib.sha256(raw.encode("utf-8")).hexdigest()
    assert result.severity == "critical"
    provenance = result.provenance
    assert provenance["source_format"] == "sigma"
    assert provenance["sha256"] == result.sha256
    assert provenance["id"] == "sigma-test-001"
    assert provenance["title"] == "Sigma test rule"
    assert provenance["author"] == "Test Author"
    assert provenance["status"] == "test"
    assert provenance["references"] == ["https://example.invalid/rules/sigma-test-001"]
    assert provenance["canonical_mapping"]["condition"] == "selection"
    assert provenance["canonical_mapping"]["fields"] == {"EventID": "event_code"}
    assert provenance["canonical_mapping"]["required_sources"] == ["security"]


def test_unsupported_field_is_rejected() -> None:
    result = validate_sigma(
        _rule(["  selection:", "    UnknownField: value", "  condition: selection"])
    )
    assert not result.valid
    assert "sigma.unsupported_field" in result.errors
    assert result.definition == {}


def test_unsupported_modifier_is_rejected() -> None:
    result = validate_sigma(
        _rule(
            [
                "  selection:",
                "    CommandLine|contains: powershell",
                "  condition: selection",
            ]
        )
    )
    assert not result.valid
    assert "sigma.unsupported_modifier" in result.errors
    assert "sigma.unsupported_field" not in result.errors


def test_aggregations_are_rejected() -> None:
    detection = ["  selection:", "    EventID: 4624"]
    condition_aggregation = validate_sigma(
        _rule(detection + ["  condition: selection | count() > 5"])
    )
    assert "sigma.unsupported_aggregation" in condition_aggregation.errors
    timeframe_aggregation = validate_sigma(
        _rule(detection + ["  condition: selection", "  timeframe: 5m"])
    )
    assert "sigma.unsupported_aggregation" in timeframe_aggregation.errors


@pytest.mark.parametrize(
    "condition",
    ["selection and", "selection.x", "__import__('os')", "2 of selection", "(selection"],
)
def test_unsupported_condition_is_rejected(condition: str) -> None:
    result = validate_sigma(
        _rule(["  selection:", "    EventID: 4624", f"  condition: {condition}"])
    )
    assert not result.valid
    assert "sigma.unsupported_condition" in result.errors


def test_aliases_and_yaml_tags_are_rejected() -> None:
    alias_rule = "\n".join(
        [
            "title: Alias rule",
            "logsource:",
            "  product: windows",
            "  service: security",
            "detection:",
            "  selection: &sel",
            "    EventID: 4624",
            "  copy: *sel",
            "  condition: selection",
            "",
        ]
    )
    aliased = validate_sigma(alias_rule)
    assert "sigma.invalid_yaml" in aliased.errors
    tagged = validate_sigma(
        _rule(
            [
                "  selection:",
                "    EventID: !!python/object/apply:os.system ['id']",
                "  condition: selection",
            ]
        )
    )
    assert "sigma.invalid_yaml" in tagged.errors


def test_oversized_input_is_rejected_but_preserved() -> None:
    raw = "title: " + "x" * (64 * 1024) + "\n"
    result = validate_sigma(raw)
    assert not result.valid
    assert "sigma.too_large" in result.errors
    assert result.raw == raw
    assert result.sha256 == hashlib.sha256(raw.encode("utf-8")).hexdigest()


def test_malformed_yaml_is_rejected() -> None:
    result = validate_sigma("title: [unterminated\n")
    assert not result.valid
    assert "sigma.invalid_yaml" in result.errors


def test_non_mapping_top_level_is_rejected() -> None:
    result = validate_sigma("- item\n")
    assert not result.valid
    assert "sigma.invalid_structure" in result.errors


def test_unknown_top_level_field_is_rejected() -> None:
    result = validate_sigma(
        _rule(
            ["  selection:", "    EventID: 4624", "  condition: selection"],
            extra=["unexpected: value"],
        )
    )
    assert not result.valid
    assert "sigma.invalid_structure" in result.errors
