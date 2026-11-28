from __future__ import annotations

from typing import Any

import pytest

import app.core.rate_limit as rate_limit
from app.core.config import Settings
from app.core.errors import AppError


class _ExpireFailureRedis:
    async def incr(self, _key: str) -> int:
        return 1

    async def expire(self, _key: str, _seconds: int) -> None:
        raise ConnectionError("expire failed")

    async def delete(self, _key: str) -> None:
        return None


def _production_overrides(**overrides: Any) -> dict[str, Any]:
    base: dict[str, Any] = {
        "app_env": "production",
        "database_url": "postgresql+asyncpg://user:password@127.0.0.1:5432/kerbsentra",
        "auth_cookie_secure": True,
        "ingestion_shared_secret": "production-test-secret",
        "wazuh_integration_mode": "disabled",
        "directory_integration_mode": "disabled",
    }
    base.update(overrides)
    return base


def test_production_rejects_in_process_rate_limiter() -> None:
    with pytest.raises(ValueError, match="RATE_LIMIT_BACKEND=redis is required in production"):
        Settings(
            **_production_overrides(
                rate_limit_backend="memory",
                redis_enabled=False,
            )
        )


def test_production_accepts_shared_redis_rate_limiter() -> None:
    settings = Settings(
        **_production_overrides(
            rate_limit_backend="redis",
            redis_enabled=True,
        )
    )
    assert settings.rate_limit_backend == "redis"
    assert settings.redis_enabled is True


async def test_redis_expiration_failure_fails_closed(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(rate_limit, "get_redis", lambda: _ExpireFailureRedis())
    limiter = rate_limit.RedisRateLimiter()

    with pytest.raises(AppError) as exc_info:
        await limiter.allow("login:ip:test", 10, 900)

    assert exc_info.value.status_code == 503
    assert exc_info.value.code == "security.control_unavailable"
    assert exc_info.value.message == "rate limiting is unavailable"
    assert exc_info.value.headers["Retry-After"] == "900"
    assert "expire failed" not in str(exc_info.value)
