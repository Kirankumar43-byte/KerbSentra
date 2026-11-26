from __future__ import annotations

import hashlib
import re
from collections.abc import Iterable
from dataclasses import dataclass
from typing import Any, Literal, cast

import yaml

type _Ast = (
    tuple[Literal["leaf"], str]
    | tuple[Literal["not"], _Ast]
    | tuple[Literal["and"], tuple[_Ast, ...]]
    | tuple[Literal["or"], tuple[_Ast, ...]]
    | tuple[Literal["any"], str]
    | tuple[Literal["all"], str]
)
type _Node = dict[str, object]

_MAX_BYTES = 64 * 1024
_FAILED = object()

_ALLOWED_TOP_LEVEL = frozenset(
    {
        "title",
        "id",
        "description",
        "status",
        "level",
        "tags",
        "references",
        "author",
        "logsource",
        "detection",
        "falsepositives",
        "fields",
    }
)
_EXTENSION_PREFIX = "x-kerbsentra-"

_ALLOWED_TAGS = frozenset(
    {
        "tag:yaml.org,2002:map",
        "tag:yaml.org,2002:seq",
        "tag:yaml.org,2002:str",
        "tag:yaml.org,2002:int",
        "tag:yaml.org,2002:float",
        "tag:yaml.org,2002:bool",
        "tag:yaml.org,2002:null",
    }
)

_FIELD_MAPPINGS = {
    "EventID": "event_code",
    "Channel": "attributes.channel",
    "Provider": "attributes.provider",
    "Provider_Name": "attributes.provider",
    "TargetUserName": "identity_name",
    "SubjectUserName": "target_identity_name",
    "Computer": "asset_name",
    "ComputerName": "asset_name",
    "IpAddress": "source_ip",
    "SourceIp": "source_ip",
    "CommandLine": "attributes.command_line",
    "Image": "attributes.image",
    "ParentImage": "attributes.parent_image",
    "LogonType": "attributes.LogonType",
    "Status": "attributes.Status",
    "SubStatus": "attributes.SubStatus",
    "TargetLogonId": "session_ref",
    "rule.level": "attributes.rule_level",
}

_ATTACK_NAMES = {
    "T1110": "Brute Force",
    "T1110.003": "Password Spraying",
    "T1110.004": "Credential Stuffing",
    "T1110.001": "Password Guessing",
    "T1136": "Create Account",
    "T1136.001": "Local Account",
    "T1098": "Account Manipulation",
    "T1558": "Steal or Forge Kerberos Tickets",
    "T1059.001": "PowerShell",
    "T1021": "Remote Services",
    "T1078": "Valid Accounts",
    "T1562": "Impair Defenses",
}

_LEVELS = {
    "info": "low",
    "informational": "low",
    "low": "low",
    "medium": "medium",
    "high": "high",
    "critical": "critical",
}

_EVIDENCE_FIELDS = [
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
]

_AGGREGATION = re.compile(
    r"\b(?:count|min|max|sum|avg)\s*\(|\b(?:near|timeframe)\b|\|",
    re.IGNORECASE,
)
_IDENTIFIER = re.compile(r"[A-Za-z_][A-Za-z0-9_]*\Z")
_TOKEN = re.compile(r"\s*(?:([()])|([A-Za-z_][A-Za-z0-9_]*\*?)|([0-9]+)|(\S))")
_RESERVED = frozenset({"and", "or", "not", "of", "all", "them"})


@dataclass
class SigmaValidation:
    valid: bool
    errors: list[str]
    title: str
    description: str
    severity: str
    source_type: str
    required_sources: list[str]
    required_fields: list[str]
    definition: dict[str, Any]
    provenance: dict[str, Any]
    mitre_techniques: list[dict[str, str]]
    sha256: str
    raw: str


def validate_sigma(text: str) -> SigmaValidation:
    source = cast(object, text)
    raw = text if isinstance(source, str) else ""
    digest = hashlib.sha256(raw.encode("utf-8")).hexdigest()
    result = SigmaValidation(
        valid=False,
        errors=[],
        title="",
        description="",
        severity="low",
        source_type="sigma",
        required_sources=[],
        required_fields=[],
        definition={},
        provenance={},
        mitre_techniques=[],
        sha256=digest,
        raw=raw,
    )
    if not isinstance(source, str):
        _add_error(result.errors, "sigma.invalid_structure")
        result.provenance = _provenance({}, digest, "", {}, {}, [], [])
        return result
    if len(raw.encode("utf-8")) > _MAX_BYTES:
        _add_error(result.errors, "sigma.too_large")
        result.provenance = _provenance({}, digest, "", {}, {}, [], [])
        return result
    data = _load_data(raw, result.errors)
    if data is _FAILED:
        result.provenance = _provenance({}, digest, "", {}, {}, [], [])
        return result
    if not isinstance(data, dict):
        _add_error(result.errors, "sigma.invalid_structure")
        result.provenance = _provenance({}, digest, "", {}, {}, [], [])
        return result
    document = cast(dict[str, object], data)

    result.title = _text(document.get("title"))
    result.description = _text(document.get("description"))
    result.severity = _LEVELS.get(_text(document.get("level")).strip().casefold(), "low")
    result.mitre_techniques = _mitre_techniques(document.get("tags"), result.errors)
    _check_top_level(document, result.errors)
    sources = _map_logsource(document.get("logsource"), result.errors)
    selections, condition = _parse_detection(document.get("detection"), result.errors)

    node: _Node | None = None
    fields: list[str] = []
    field_map: dict[str, str] = {}
    if condition is not None:
        parsed = _parse_condition(condition, result.errors)
        if parsed is not None:
            node, fields, field_map = _resolve(parsed, selections, result.errors)

    if not result.errors:
        if node is None:
            _add_error(result.errors, "sigma.invalid_detection")
        else:
            result.required_sources = list(sources)
            result.required_fields = list(dict.fromkeys(fields))
            result.definition = _build_definition(
                node, result.required_sources, result.required_fields
            )
            result.valid = True

    canonical_node: _Node = node if node is not None else {}
    result.provenance = _provenance(
        document,
        digest,
        condition or "",
        canonical_node,
        field_map,
        result.required_sources,
        result.required_fields,
    )
    return result


def _add_error(errors: list[str], code: str) -> None:
    if code not in errors:
        errors.append(code)


def _text(value: object) -> str:
    if isinstance(value, (str, int, float, bool)):
        return str(value)
    return ""


def _load_data(text: str, errors: list[str]) -> object:
    if not _safe_yaml_events(text):
        _add_error(errors, "sigma.invalid_yaml")
        return _FAILED
    try:
        data = yaml.safe_load(text)
    except yaml.YAMLError:
        _add_error(errors, "sigma.invalid_yaml")
        return _FAILED
    if not _data_only(data, set()):
        _add_error(errors, "sigma.invalid_yaml")
        return _FAILED
    return data


def _safe_yaml_events(text: str) -> bool:
    try:
        events = cast(Iterable[object], yaml.parse(text, Loader=yaml.SafeLoader))
        for event in events:
            if isinstance(event, yaml.AliasEvent):
                return False
            tag = cast(object, getattr(event, "tag", None))
            if tag is not None and tag not in _ALLOWED_TAGS:
                return False
    except yaml.YAMLError:
        return False
    return True


def _data_only(value: object, seen: set[int]) -> bool:
    if value is None or isinstance(value, (str, int, float, bool)):
        return True
    if not isinstance(value, (list, dict)):
        return False
    identifier = id(cast(object, value))
    if identifier in seen:
        return False
    seen.add(identifier)
    if isinstance(value, list):
        return all(_data_only(item, seen) for item in cast(list[object], value))
    return all(
        isinstance(key, str) and _data_only(item, seen)
        for key, item in cast(dict[object, object], value).items()
    )


def _check_top_level(data: dict[str, object], errors: list[str]) -> None:
    for key in data:
        if key not in _ALLOWED_TOP_LEVEL and not key.startswith(_EXTENSION_PREFIX):
            _add_error(errors, "sigma.invalid_structure")


def _map_logsource(value: object, errors: list[str]) -> list[str]:
    if not isinstance(value, dict):
        _add_error(errors, "sigma.unsupported_logsource")
        return []
    logsource = cast(dict[object, object], value)
    product = _text(logsource.get("product")).strip().casefold()
    service = _text(logsource.get("service")).strip().casefold()
    category = _text(logsource.get("category")).strip().casefold()
    if product != "windows":
        _add_error(errors, "sigma.unsupported_logsource")
        return []
    if service == "security":
        return ["security"]
    if service == "sysmon" or category == "process_creation":
        return ["sysmon"]
    _add_error(errors, "sigma.unsupported_logsource")
    return []


def _mitre_techniques(value: object, errors: list[str]) -> list[dict[str, str]]:
    if value is None:
        value = []
    if not isinstance(value, list):
        _add_error(errors, "sigma.invalid_structure")
        return []
    techniques: list[dict[str, str]] = []
    seen: set[str] = set()
    for tag in cast(list[object], value):
        if not isinstance(tag, str):
            _add_error(errors, "sigma.invalid_structure")
            continue
        lowered = tag.strip().casefold()
        if not lowered.startswith("attack."):
            continue
        identifier = lowered.removeprefix("attack.").upper()
        name = _ATTACK_NAMES.get(identifier)
        if name is None:
            _add_error(errors, "sigma.unsupported_mitre")
            continue
        if identifier not in seen:
            seen.add(identifier)
            techniques.append({"id": identifier, "name": name})
    return techniques


def _parse_detection(
    value: object, errors: list[str]
) -> tuple[dict[str, dict[str, object]], str | None]:
    if not isinstance(value, dict):
        _add_error(errors, "sigma.invalid_detection")
        return {}, None
    detection = cast(dict[object, object], value)
    raw_condition = detection.get("condition")
    condition: str | None
    if not isinstance(raw_condition, str) or not raw_condition.strip():
        _add_error(errors, "sigma.invalid_detection")
        condition = None
    elif _AGGREGATION.search(raw_condition):
        _add_error(errors, "sigma.unsupported_aggregation")
        condition = None
    else:
        condition = raw_condition.strip()

    selections: dict[str, dict[str, object]] = {}
    for key, item in detection.items():
        name = cast(str, key)
        if name == "condition":
            continue
        if _AGGREGATION.search(name):
            _add_error(errors, "sigma.unsupported_aggregation")
            continue
        if not _IDENTIFIER.fullmatch(name) or not isinstance(item, dict) or not item:
            _add_error(errors, "sigma.invalid_detection")
            continue
        selections[name] = cast(dict[str, object], item)
    return selections, condition


def _parse_condition(condition: str, errors: list[str]) -> _Ast | None:
    tokens = _tokenize(condition)
    if tokens is None:
        _add_error(errors, "sigma.unsupported_condition")
        return None
    parsed = _ConditionParser(tokens).parse()
    if parsed is None:
        _add_error(errors, "sigma.unsupported_condition")
    return parsed


def _tokenize(text: str) -> list[tuple[str, str]] | None:
    tokens: list[tuple[str, str]] = []
    position = 0
    while position < len(text):
        match = _TOKEN.match(text, position)
        if match is None:
            if text[position:].strip():
                return None
            break
        if match.group(1) is not None:
            tokens.append(("PAREN", match.group(1)))
        elif match.group(2) is not None:
            tokens.append(("NAME", match.group(2)))
        elif match.group(3) is not None:
            tokens.append(("NUMBER", match.group(3)))
        else:
            return None
        position = match.end()
    return tokens


class _ConditionParser:
    def __init__(self, tokens: list[tuple[str, str]]) -> None:
        self._tokens = tokens
        self._position = 0

    def parse(self) -> _Ast | None:
        node = self._parse_or()
        if node is None or self._position != len(self._tokens):
            return None
        return node

    def _peek(self, value: str | None = None) -> bool:
        if self._position >= len(self._tokens):
            return False
        kind, text = self._tokens[self._position]
        if value is None:
            return True
        if kind == "NAME":
            return text.casefold() == value.casefold()
        return text == value

    def _advance(self) -> tuple[str, str]:
        token = self._tokens[self._position]
        self._position += 1
        return token

    def _parse_or(self) -> _Ast | None:
        children: list[_Ast] = []
        child = self._parse_and()
        if child is None:
            return None
        children.append(child)
        while self._peek("or"):
            self._advance()
            child = self._parse_and()
            if child is None:
                return None
            children.append(child)
        result: _Ast = children[0] if len(children) == 1 else ("or", tuple(children))
        return result

    def _parse_and(self) -> _Ast | None:
        children: list[_Ast] = []
        child = self._parse_not()
        if child is None:
            return None
        children.append(child)
        while self._peek("and"):
            self._advance()
            child = self._parse_not()
            if child is None:
                return None
            children.append(child)
        result: _Ast = children[0] if len(children) == 1 else ("and", tuple(children))
        return result

    def _parse_not(self) -> _Ast | None:
        if self._peek("not"):
            self._advance()
            child = self._parse_not()
            if child is None:
                return None
            return ("not", child)
        return self._parse_primary()

    def _parse_primary(self) -> _Ast | None:
        if self._peek("("):
            self._advance()
            node = self._parse_or()
            if node is None or not self._peek(")"):
                return None
            self._advance()
            return node
        if self._position >= len(self._tokens):
            return None
        kind, text = self._tokens[self._position]
        if kind == "NUMBER":
            return self._parse_of()
        if kind == "NAME":
            lowered = text.casefold()
            if lowered == "all":
                return self._parse_of()
            if lowered in _RESERVED or text.endswith("*"):
                return None
            if not _IDENTIFIER.fullmatch(text):
                return None
            self._advance()
            return ("leaf", text)
        return None

    def _parse_of(self) -> _Ast | None:
        quantity_kind, quantity_text = self._advance()
        if quantity_kind == "NUMBER" and quantity_text != "1":
            return None
        if not self._peek("of"):
            return None
        self._advance()
        if self._position >= len(self._tokens):
            return None
        kind, text = self._tokens[self._position]
        if kind != "NAME":
            return None
        lowered = text.casefold()
        if lowered in {"and", "or", "not", "of"}:
            return None
        if lowered == "them":
            operand = "them"
        elif text.endswith("*"):
            if not _IDENTIFIER.fullmatch(text[:-1]):
                return None
            operand = text
        else:
            if lowered in _RESERVED or not _IDENTIFIER.fullmatch(text):
                return None
            operand = text
        self._advance()
        if quantity_kind == "NUMBER":
            return ("any", operand)
        return ("all", operand)


def _resolve(
    node: _Ast,
    selections: dict[str, dict[str, object]],
    errors: list[str],
) -> tuple[_Node | None, list[str], dict[str, str]]:
    match node:
        case ("leaf", name):
            selection = selections.get(name)
            if selection is None:
                _add_error(errors, "sigma.invalid_detection")
                return None, [], {}
            return _selection_node(selection, errors)
        case ("not", child):
            resolved, fields, mapping = _resolve(child, selections, errors)
            if resolved is None:
                return None, fields, mapping
            return {"not": resolved}, fields, mapping
        case ("and", items) | ("or", items):
            group_children: list[_Node] = []
            group_fields: list[str] = []
            group_mapping: dict[str, str] = {}
            for item in items:
                resolved, child_fields, child_mapping = _resolve(item, selections, errors)
                if resolved is not None:
                    group_children.append(resolved)
                group_fields.extend(child_fields)
                group_mapping.update(child_mapping)
            if len(group_children) != len(items):
                return None, group_fields, group_mapping
            group_key = "all" if node[0] == "and" else "any"
            return {group_key: group_children}, group_fields, group_mapping
        case ("any", operand) | ("all", operand):
            names = _operand_names(operand, selections)
            if not names:
                _add_error(errors, "sigma.invalid_detection")
                return None, [], {}
            selection_children: list[_Node] = []
            selection_fields: list[str] = []
            selection_mapping: dict[str, str] = {}
            for name in names:
                resolved, child_fields, child_mapping = _resolve(("leaf", name), selections, errors)
                if resolved is not None:
                    selection_children.append(resolved)
                selection_fields.extend(child_fields)
                selection_mapping.update(child_mapping)
            if len(selection_children) != len(names):
                return None, selection_fields, selection_mapping
            selection_key = "any" if node[0] == "any" else "all"
            return {selection_key: selection_children}, selection_fields, selection_mapping
    _add_error(errors, "sigma.unsupported_condition")
    return None, [], {}


def _operand_names(operand: str, selections: dict[str, dict[str, object]]) -> list[str]:
    if operand == "them":
        return list(selections)
    if operand.endswith("*"):
        prefix = operand[:-1]
        return [name for name in selections if name.startswith(prefix)]
    return [operand] if operand in selections else []


def _selection_node(
    selection: dict[str, object], errors: list[str]
) -> tuple[_Node | None, list[str], dict[str, str]]:
    leaves: list[_Node] = []
    fields: list[str] = []
    mapping: dict[str, str] = {}
    for name, value in selection.items():
        if "|" in name:
            _add_error(errors, "sigma.unsupported_modifier")
            continue
        if _AGGREGATION.search(name):
            _add_error(errors, "sigma.unsupported_aggregation")
            continue
        target = _FIELD_MAPPINGS.get(name)
        if target is None:
            _add_error(errors, "sigma.unsupported_field")
            continue
        leaf = _leaf_condition(target, value, errors)
        if leaf is None:
            continue
        leaves.append(leaf)
        fields.append(target)
        mapping[name] = target
    if not leaves:
        return None, fields, mapping
    if len(leaves) == 1:
        return leaves[0], fields, mapping
    return {"all": leaves}, fields, mapping


def _leaf_condition(field: str, value: object, errors: list[str]) -> _Node | None:
    if isinstance(value, (str, int, float, bool)):
        return {"field": field, "op": "eq", "value": value}
    if isinstance(value, list):
        items = cast(list[object], value)
        if items and all(isinstance(item, (str, int, float, bool)) for item in items):
            return {"field": field, "op": "in", "values": items}
    _add_error(errors, "sigma.invalid_detection")
    return None


def _build_definition(node: _Node, sources: list[str], fields: list[str]) -> dict[str, Any]:
    if "identity_name" in fields:
        correlation = ["identity_name"]
    elif "asset_name" in fields:
        correlation = ["asset_name"]
    elif "source_ip" in fields:
        correlation = ["source_ip"]
    else:
        correlation = []
    return {
        "schema_version": 1,
        "required_sources": list(sources),
        "required_fields": list(fields),
        "selection": node,
        "correlation": {"fields": correlation},
        "window_seconds": 600,
        "threshold": {"count": 1},
        "dedupe_bucket_seconds": 600,
        "suppression_seconds": 900,
        "evidence_fields": list(_EVIDENCE_FIELDS),
    }


def _provenance(
    data: dict[str, object],
    digest: str,
    condition: str,
    node: _Node,
    field_map: dict[str, str],
    sources: list[str],
    fields: list[str],
) -> dict[str, Any]:
    references = data.get("references", [])
    return {
        "id": _text(data.get("id")),
        "title": _text(data.get("title")),
        "author": _text(data.get("author")),
        "status": _text(data.get("status")),
        "references": references,
        "source_format": "sigma",
        "sha256": digest,
        "canonical_mapping": {
            "condition": condition,
            "selection": dict(node),
            "fields": dict(field_map),
            "required_sources": list(sources),
            "required_fields": list(fields),
        },
    }
