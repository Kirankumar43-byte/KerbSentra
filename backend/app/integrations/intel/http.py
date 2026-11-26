from __future__ import annotations

import ipaddress
import socket
from datetime import datetime, timedelta
from typing import Any, cast
from urllib.parse import ParseResult, urlparse

import httpx

from app.core.config import Settings
from app.core.time import utc_now
from app.integrations.intel.base import IntelLookup, IntelQuery, IntelStatus

_REPUTATIONS = {"benign", "unknown", "suspicious", "malicious"}
_DATA_CLASSES = {"lab_live", "synthetic_fixture", "demo"}
_TARGET_ERROR = "Configured provider target is not allowed."
_REBIND_ERROR = "Provider address changed since validation."
_BLOCKED_NETWORKS = tuple(
    ipaddress.ip_network(network)
    for network in (
        "0.0.0.0/8",
        "10.0.0.0/8",
        "100.64.0.0/10",
        "127.0.0.0/8",
        "169.254.0.0/16",
        "172.16.0.0/12",
        "192.0.0.0/24",
        "192.0.2.0/24",
        "192.88.99.0/24",
        "192.168.0.0/16",
        "198.18.0.0/15",
        "198.51.100.0/24",
        "203.0.113.0/24",
        "224.0.0.0/4",
        "240.0.0.0/4",
        "::/128",
        "::1/128",
        "fc00::/7",
        "fe80::/10",
        "ff00::/8",
        "2001:db8::/32",
    )
)


def _is_public_address(address: ipaddress.IPv4Address | ipaddress.IPv6Address) -> bool:
    candidate = address.ipv4_mapped if isinstance(address, ipaddress.IPv6Address) else None
    resolved = candidate or address
    blocked_flags = (
        resolved.is_private,
        resolved.is_reserved,
        resolved.is_loopback,
        resolved.is_link_local,
        resolved.is_multicast,
        resolved.is_unspecified,
    )
    if any(blocked_flags):
        return False
    return not any(resolved in network for network in _BLOCKED_NETWORKS)


def _resolve_public_hostname(host: str, port: int) -> set[str] | None:
    try:
        infos = socket.getaddrinfo(host, port, type=socket.SOCK_STREAM)
    except OSError:
        return None
    addresses: set[str] = set()
    for info in infos:
        try:
            address = ipaddress.ip_address(info[4][0])
        except ValueError:
            return None
        if not _is_public_address(address):
            return None
        addresses.add(str(address))
    return addresses or None


class HttpProvider:
    def __init__(self, settings: Settings) -> None:
        self._base_url = settings.threat_intel_base_url.strip().rstrip("/")
        self._api_key = settings.threat_intel_api_key.get_secret_value()
        self._timeout = settings.threat_intel_timeout_seconds
        self._max_bytes = settings.threat_intel_max_response_bytes
        self._ttl_seconds = settings.threat_intel_cache_ttl_seconds
        self._host: str | None = None
        self._port: int | None = None
        self._addresses: set[str] = set()
        self._target_error: str | None = self._validate_target(settings.app_env)

    def _validate_target(self, app_env: str) -> str | None:
        try:
            parsed: ParseResult = urlparse(self._base_url)
        except ValueError:
            return _TARGET_ERROR
        if parsed.scheme not in {"http", "https"}:
            return _TARGET_ERROR
        if app_env == "production" and parsed.scheme != "https":
            return _TARGET_ERROR
        if parsed.username or parsed.password or parsed.query or parsed.fragment:
            return _TARGET_ERROR
        host = parsed.hostname
        if not host:
            return _TARGET_ERROR
        try:
            port = parsed.port or (443 if parsed.scheme == "https" else 80)
        except ValueError:
            return _TARGET_ERROR
        if not 1 <= port <= 65_535:
            return _TARGET_ERROR
        self._host = host
        self._port = port
        try:
            literal = ipaddress.ip_address(host)
        except ValueError:
            addresses = _resolve_public_hostname(host, port)
            if addresses is None:
                return _TARGET_ERROR
            self._addresses = addresses
            return None
        if not _is_public_address(literal):
            return _TARGET_ERROR
        self._addresses = {str(literal)}
        return None

    def _target_still_valid(self) -> bool:
        if self._target_error is not None or self._host is None or self._port is None:
            return False
        try:
            literal = ipaddress.ip_address(self._host)
        except ValueError:
            return _resolve_public_hostname(self._host, self._port) == self._addresses
        return str(literal) in self._addresses

    async def lookup(self, query: IntelQuery) -> IntelLookup:
        fetched_at = utc_now()
        if self._target_error is not None:
            return self._failure("unavailable", fetched_at, self._target_error)
        if not self._target_still_valid():
            return self._failure("unavailable", fetched_at, _REBIND_ERROR)
        headers = {"Accept": "application/json"}
        if self._api_key:
            headers["Authorization"] = f"Bearer {self._api_key}"
        payload = {"indicator_type": query.indicator_type, "value": query.value}
        try:
            async with httpx.AsyncClient(
                base_url=self._base_url,
                timeout=httpx.Timeout(self._timeout),
                follow_redirects=False,
            ) as client:
                response = await client.post("/lookup", json=payload, headers=headers)
        except (httpx.HTTPError, ValueError, OSError):
            return self._failure(
                "unavailable",
                fetched_at,
                "Configured provider did not return a usable response.",
            )
        if response.status_code in {301, 302, 303, 307, 308}:
            return self._failure("unavailable", fetched_at, "Provider redirects are not followed.")
        if response.status_code == 404:
            return self._failure(
                "not_found", fetched_at, "Provider has no record for this indicator."
            )
        if response.status_code != 200:
            return self._failure(
                "unavailable", fetched_at, "Configured provider returned an unusable status."
            )
        content_type = response.headers.get("content-type", "").split(";", 1)[0].strip().lower()
        if content_type != "application/json":
            return self._failure("invalid_output", fetched_at, "Provider did not return JSON.")
        content_length = response.headers.get("content-length")
        if content_length and content_length.isdigit() and int(content_length) > self._max_bytes:
            return self._failure(
                "invalid_output",
                fetched_at,
                "Provider response exceeded the configured size limit.",
            )
        body = response.content
        if len(body) > self._max_bytes:
            return self._failure(
                "invalid_output",
                fetched_at,
                "Provider response exceeded the configured size limit.",
            )
        try:
            parsed: Any = response.json()
        except ValueError:
            return self._failure("invalid_output", fetched_at, "Provider returned malformed JSON.")
        return self._validate(parsed, query, fetched_at)

    def _validate(self, value: Any, query: IntelQuery, fetched_at: datetime) -> IntelLookup:
        if not isinstance(value, dict):
            return self._invalid(fetched_at)
        data = cast(dict[str, Any], value)
        provider_ref_value = data.get("provider_ref")
        confidence_value = data.get("confidence")
        attribution_value = data.get("attribution")
        reputation_value = data.get("reputation")
        data_class_value = data.get("data_class", "lab_live")
        if not isinstance(provider_ref_value, str) or not 1 <= len(provider_ref_value) <= 255:
            return self._invalid(fetched_at)
        if not isinstance(confidence_value, (int, float)) or isinstance(confidence_value, bool):
            return self._invalid(fetched_at)
        if not 0.0 <= float(confidence_value) <= 1.0:
            return self._invalid(fetched_at)
        if not isinstance(attribution_value, str) or not 1 <= len(attribution_value) <= 255:
            return self._invalid(fetched_at)
        if not isinstance(reputation_value, str) or reputation_value not in _REPUTATIONS:
            return self._invalid(fetched_at)
        if not isinstance(data_class_value, str) or data_class_value not in _DATA_CLASSES:
            return self._invalid(fetched_at)
        provider_ref: str = provider_ref_value
        confidence: float = float(confidence_value)
        attribution: str = attribution_value
        reputation: str = reputation_value
        data_class: str = data_class_value
        raw: dict[str, Any] = {
            "indicator_type": query.indicator_type,
            "value": query.value,
            "provider_ref": provider_ref,
            "confidence": confidence,
            "attribution": attribution,
            "reputation": reputation,
            "data_class": data_class,
        }
        return IntelLookup(
            status="ok",
            provider="http",
            provider_ref=provider_ref,
            confidence=confidence,
            attribution=attribution,
            fetched_at=fetched_at,
            expires_at=fetched_at + timedelta(seconds=self._ttl_seconds),
            raw=raw,
            limitations=(
                "Live provider output is untrusted and is stored only as attribution data.",
            ),
        )

    def _invalid(self, fetched_at: datetime) -> IntelLookup:
        return self._failure(
            "invalid_output",
            fetched_at,
            "Provider output did not match the accepted enrichment schema.",
        )

    def _failure(
        self,
        status: IntelStatus,
        fetched_at: datetime,
        limitation: str,
    ) -> IntelLookup:
        return IntelLookup(
            status=status,
            provider="http",
            fetched_at=fetched_at,
            expires_at=fetched_at + timedelta(seconds=self._ttl_seconds),
            limitations=(limitation,),
        )
