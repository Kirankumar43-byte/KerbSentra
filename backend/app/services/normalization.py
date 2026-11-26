from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any, Literal, cast

from app.schemas.ingestion import IngestionEventEnvelope, SourceType

Outcome = Literal["success", "failure", "unknown"]

_SENSITIVE_FRAGMENTS = ("password", "secret", "token", "hash", "credential")
_SUCCESS_STATUSES = {"0", "0x0", "0x00000000", "success"}

_WINDOWS_ACTIONS = {
    4624: "logon",
    4625: "logon_failed",
    4634: "logoff",
    4647: "user_initiated_logoff",
    4648: "explicit_credential_logon",
    4672: "special_privilege_assigned",
    4720: "user_account_created",
    4722: "user_account_enabled",
    4723: "password_change_attempt",
    4724: "password_reset_attempt",
    4725: "user_account_disabled",
    4726: "user_account_deleted",
    4732: "member_added_to_group",
    4733: "member_removed_from_group",
    4735: "local_group_created",
    4740: "account_locked",
    4756: "member_added_to_universal_group",
    4767: "account_unlocked",
    4768: "kerberos_ticket_requested",
    4769: "kerberos_service_ticket_requested",
    4771: "kerberos_preauthentication_failed",
    4776: "ntlm_authentication",
    4778: "session_reconnected",
    4779: "session_disconnected",
}

_WINDOWS_FAILURE_CODES = {4625, 4771}

_SYSMON_ACTIONS = {
    1: "process_created",
    3: "network_connection",
    7: "image_loaded",
    8: "remote_thread_created",
    10: "process_accessed",
    11: "file_created",
    12: "registry_key_created",
    13: "registry_value_set",
    14: "registry_key_renamed",
    22: "dns_query",
    23: "file_deleted",
}


@dataclass(frozen=True)
class NormalizationResult:
    provider: str
    event_code: str
    action: str
    outcome: Outcome
    identity_name: str | None
    target_identity_name: str | None
    asset_name: str | None
    source_ip: str | None
    session_ref: str | None
    mitre_technique: str | None
    attributes: dict[str, Any]


@dataclass(frozen=True)
class NormalizedEnvelope:
    occurred_at: datetime
    clock_skew_seconds: float
    result: NormalizationResult


def canonical_json_bytes(value: dict[str, Any]) -> bytes:
    return json.dumps(
        value,
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
        default=str,
    ).encode("utf-8")


def canonical_json_hash(value: dict[str, Any]) -> str:
    return hashlib.sha256(canonical_json_bytes(value)).hexdigest()


def validate_envelope(raw: dict[str, Any]) -> IngestionEventEnvelope:
    return IngestionEventEnvelope.model_validate(raw)


def normalize_envelope(
    envelope: IngestionEventEnvelope,
    source_type: SourceType,
    server_time: datetime,
    max_clock_skew_seconds: int,
) -> NormalizedEnvelope:
    occurred_at, timezone_assumed = _parse_recorded_at(envelope.recorded_at)
    clock_skew_seconds = round((occurred_at - server_time).total_seconds(), 3)
    if abs(clock_skew_seconds) > max_clock_skew_seconds:
        raise ValueError("recorded_at exceeds the configured clock skew limit")

    result = _normalize_payload(envelope.payload, source_type)
    if timezone_assumed:
        result.attributes["recorded_at_timezone"] = "assumed_utc"
    result.attributes["clock_skew_seconds"] = clock_skew_seconds
    return NormalizedEnvelope(
        occurred_at=occurred_at,
        clock_skew_seconds=clock_skew_seconds,
        result=result,
    )


def fallback_event_id(raw: dict[str, Any]) -> str:
    candidate = raw.get("event_id")
    if isinstance(candidate, str) and candidate.strip():
        return candidate.strip()[:255]
    return f"malformed-{canonical_json_hash(raw)[:24]}"


def _parse_recorded_at(value: datetime) -> tuple[datetime, bool]:
    if value.tzinfo is None:
        return value.replace(tzinfo=UTC), True
    return value.astimezone(UTC), False


def _normalize_payload(payload: dict[str, Any], source_type: SourceType) -> NormalizationResult:
    if source_type == "windows_event_log":
        return _normalize_windows(payload)
    if source_type == "sysmon":
        return _normalize_sysmon(payload)
    return _normalize_wazuh(payload)


def _normalize_windows(payload: dict[str, Any]) -> NormalizationResult:
    provider = _text(payload.get("provider")) or ""
    if provider and "security" not in provider.lower():
        raise ValueError("payload provider does not match Windows Security telemetry")
    event_id = _event_code(payload.get("event_id"))
    event_number = int(event_id) if event_id.isdigit() else None
    if event_number is None or event_number not in _WINDOWS_ACTIONS:
        raise ValueError(f"unsupported Windows Security event id {event_id}")
    data = _mapping(payload.get("event_data"), "event_data")
    identity = _text(data.get("TargetUserName")) or _text(data.get("SubjectUserName"))
    target = _text(data.get("SubjectUserName"))
    if identity is not None and target == identity:
        target = None
    status = _text(data.get("Status")) or _text(data.get("SubStatus"))
    outcome: Outcome = "unknown"
    if event_number in _WINDOWS_FAILURE_CODES:
        outcome = "failure"
    elif status is not None:
        outcome = "success" if status.lower() in _SUCCESS_STATUSES else "failure"
    attributes = _redacted(data)
    attributes.update(
        {
            "channel": _text(payload.get("channel")),
            "provider": provider,
            "keywords": _text(payload.get("keywords")),
        }
    )
    return NormalizationResult(
        provider="security",
        event_code=event_id,
        action=_WINDOWS_ACTIONS[event_number],
        outcome=outcome,
        identity_name=identity,
        target_identity_name=target,
        asset_name=_text(payload.get("computer")),
        source_ip=_text(data.get("IpAddress")) or _text(data.get("SourceIp")),
        session_ref=(
            _text(data.get("TargetLogonId"))
            or _text(data.get("LogonGuid"))
            or _text(data.get("LogonID"))
        ),
        mitre_technique=_text(payload.get("mitre_technique")),
        attributes=attributes,
    )


def _normalize_sysmon(payload: dict[str, Any]) -> NormalizationResult:
    provider = _text(payload.get("provider")) or ""
    if provider and "sysmon" not in provider.lower():
        raise ValueError("payload provider does not match Sysmon telemetry")
    event_id = _event_code(payload.get("event_id"))
    event_number = int(event_id) if event_id.isdigit() else None
    if event_number is None or event_number not in _SYSMON_ACTIONS:
        raise ValueError(f"unsupported Sysmon event id {event_id}")
    data = _mapping(payload.get("event_data"), "event_data")
    identity = _text(data.get("User")) or _text(data.get("TargetUserName"))
    target = _text(data.get("TargetUserName"))
    if identity is not None and target == identity:
        target = None
    attributes = _redacted(data)
    attributes.update(
        {
            "provider": provider,
            "image": _text(data.get("Image")),
            "command_line": _text(data.get("CommandLine")),
            "parent_image": _text(data.get("ParentImage")),
        }
    )
    return NormalizationResult(
        provider="sysmon",
        event_code=event_id,
        action=_SYSMON_ACTIONS[event_number],
        outcome="unknown",
        identity_name=identity,
        target_identity_name=target,
        asset_name=_text(payload.get("computer")),
        source_ip=_text(data.get("SourceIp")),
        session_ref=_text(data.get("ProcessGuid")) or _text(data.get("LogonGuid")),
        mitre_technique=_text(payload.get("mitre_technique")),
        attributes=attributes,
    )


def _normalize_wazuh(payload: dict[str, Any]) -> NormalizationResult:
    rule = _mapping(payload.get("rule"), "rule")
    rule_id = _text(rule.get("id"))
    if rule_id is None:
        raise ValueError("Wazuh alert is missing rule.id")
    agent = _mapping(payload.get("agent"), "agent")
    data = _mapping(payload.get("data"), "data")
    identity = _text(data.get("dstuser")) or _text(data.get("user"))
    target = _text(data.get("srcuser"))
    if identity is not None and target == identity:
        target = None
    attributes = _redacted(data)
    attributes.update(
        {
            "rule_id": rule_id,
            "rule_description": _text(rule.get("description")),
            "rule_level": rule.get("level"),
            "location": _text(payload.get("location")),
            "agent_id": _text(agent.get("id")),
        }
    )
    return NormalizationResult(
        provider="wazuh",
        event_code=rule_id,
        action="wazuh_alert",
        outcome="unknown",
        identity_name=identity,
        target_identity_name=target,
        asset_name=_text(agent.get("name")) or _text(payload.get("location")),
        source_ip=_text(data.get("srcip")),
        session_ref=None,
        mitre_technique=_wazuh_mitre(rule.get("mitre")),
        attributes=attributes,
    )


def _wazuh_mitre(value: Any) -> str | None:
    if isinstance(value, dict):
        return _text(value.get("id"))
    if isinstance(value, list) and value:
        first = cast(list[Any], value)[0]
        if isinstance(first, dict):
            return _text(first.get("id"))
        return _text(first)
    return _text(value)


def _event_code(value: Any) -> str:
    if value is None:
        raise ValueError("event id is required")
    if isinstance(value, bool):
        raise ValueError("event id must be a number or text")
    if isinstance(value, int) and value > 0:
        return str(value)
    text = _text(value)
    if text is None:
        raise ValueError("event id is required")
    return text[:64]


def _mapping(value: Any, field: str) -> dict[str, Any]:
    if value is None:
        return {}
    if not isinstance(value, dict):
        raise ValueError(f"{field} must be an object")
    return cast(dict[str, Any], value)


def _text(value: Any, max_length: int = 256) -> str | None:
    if value is None:
        return None
    cleaned = str(value).strip()
    if not cleaned:
        return None
    return cleaned[:max_length]


def _redacted(value: dict[str, Any]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for key, item in value.items():
        lowered = key.lower()
        if any(fragment in lowered for fragment in _SENSITIVE_FRAGMENTS):
            continue
        if item is None or isinstance(item, (str, int, float, bool)):
            result[key[:80]] = item.strip() if isinstance(item, str) else item
    return result
