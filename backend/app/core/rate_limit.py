from __future__ import annotations

import asyncio
import contextlib
import time
from collections import deque
from collections.abc import AsyncIterator, Awaitable, Callable
from typing import Any, cast

from app.core.config import get_settings
from app.core.errors import AppError
from app.core.redis import get_redis

settings = get_settings()

_INCREMENT_AND_EXPIRE = """
local current = redis.call('INCR', KEYS[1])
if current == 1 then
    redis.call('EXPIRE', KEYS[1], ARGV[1])
end
return current
"""


class MemoryRateLimiter:
    def __init__(self) -> None:
        self._events: dict[str, deque[float]] = {}
        self._lock = asyncio.Lock()

    async def allow(self, key: str, limit: int, window_seconds: int) -> bool:
        now = time.monotonic()
        cutoff = now - window_seconds
        async with self._lock:
            bucket = self._events.setdefault(key, deque())
            while bucket and bucket[0] <= cutoff:
                bucket.popleft()
            if len(bucket) >= limit:
                return False
            bucket.append(now)
            return True

    async def reset(self) -> None:
        async with self._lock:
            self._events.clear()

    async def close(self) -> None:
        return None


class RedisRateLimiter:
    @staticmethod
    def _unavailable(window_seconds: int) -> AppError:
        return AppError(
            503,
            "security.control_unavailable",
            "rate limiting is unavailable",
            headers={"Retry-After": str(window_seconds)},
        )

    async def allow(self, key: str, limit: int, window_seconds: int) -> bool:
        client = get_redis()
        if client is None:
            raise self._unavailable(window_seconds)
        bucket = int(time.time() // window_seconds)
        redis_key = f"kerbsentra:rl:{key}:{bucket}"
        try:
            evaluator = cast(Callable[..., Awaitable[int]] | None, getattr(client, "eval", None))
            if evaluator is not None:
                try:
                    count = await evaluator(
                        _INCREMENT_AND_EXPIRE, 1, redis_key, str(window_seconds + 1)
                    )
                except Exception:
                    count = await self._fallback_increment(client, redis_key, window_seconds)
            else:
                count = await self._fallback_increment(client, redis_key, window_seconds)
            return int(count) <= limit
        except Exception as exc:
            if isinstance(exc, AppError):
                raise
            raise self._unavailable(window_seconds) from exc

    async def _fallback_increment(
        self,
        client: Any,
        redis_key: str,
        window_seconds: int,
    ) -> int:
        count = int(await client.incr(redis_key))
        try:
            await client.expire(redis_key, window_seconds + 1)
        except Exception as exc:
            with contextlib.suppress(Exception):
                await client.delete(redis_key)
            raise RuntimeError("failed to set rate limit expiration") from exc
        return count

    async def reset(self) -> None:
        client = get_redis()
        if client is None:
            return
        try:
            iterator = cast(AsyncIterator[str], client.scan_iter(match="kerbsentra:rl:*"))
            keys = [key async for key in iterator]
            if keys:
                await client.delete(*keys)
        except Exception:
            return

    async def close(self) -> None:
        return None


_limiter: MemoryRateLimiter | RedisRateLimiter | None = None


def get_rate_limiter() -> MemoryRateLimiter | RedisRateLimiter:
    global _limiter
    if _limiter is None:
        _limiter = (
            RedisRateLimiter() if settings.rate_limit_backend == "redis" else MemoryRateLimiter()
        )
    return _limiter


async def enforce_login_rate_limit(client_ip: str, email: str) -> None:
    limiter = get_rate_limiter()
    window = settings.login_rate_limit_window_seconds
    limit = settings.login_rate_limit_attempts
    checks = (
        await limiter.allow(f"login:ip:{client_ip}", limit, window),
        await limiter.allow(f"login:email:{email}", limit, window),
    )
    if not all(checks):
        raise AppError(
            429,
            "auth.rate_limited",
            "too many login attempts",
            headers={"Retry-After": str(window)},
        )


async def enforce_detection_rate_limit(actor_id: str, action: str) -> None:
    limiter = get_rate_limiter()
    window = settings.detection_rate_limit_window_seconds
    limit = settings.detection_rate_limit_attempts
    allowed = await limiter.allow(f"detection:{actor_id}:{action}", limit, window)
    if not allowed:
        raise AppError(
            429,
            "detection.rate_limited",
            "too many detection operations",
            headers={"Retry-After": str(window)},
        )


async def enforce_ai_rate_limit(actor_id: str, action: str) -> None:
    limiter = get_rate_limiter()
    window = settings.ai_rate_limit_window_seconds
    limit = settings.ai_rate_limit_attempts
    allowed = await limiter.allow(f"ai:{actor_id}:{action}", limit, window)
    if not allowed:
        raise AppError(
            429,
            "ai.rate_limited",
            "too many AI investigation requests",
            headers={"Retry-After": str(window)},
        )


async def enforce_intel_rate_limit(actor_id: str, action: str) -> None:
    limiter = get_rate_limiter()
    window = settings.threat_intel_rate_limit_window_seconds
    limit = settings.threat_intel_rate_limit_attempts
    allowed = await limiter.allow(f"intel:{actor_id}:{action}", limit, window)
    if not allowed:
        raise AppError(
            429,
            "intel.rate_limited",
            "too many threat intelligence requests",
            headers={"Retry-After": str(window)},
        )


async def reset_rate_limiter() -> None:
    limiter = get_rate_limiter()
    await limiter.reset()


async def close_rate_limiter() -> None:
    global _limiter
    if _limiter is not None:
        await _limiter.close()
        _limiter = None
