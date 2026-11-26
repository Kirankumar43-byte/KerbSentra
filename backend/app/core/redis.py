from __future__ import annotations

from redis.asyncio import Redis

from app.core.config import get_settings

settings = get_settings()
_client: Redis | None = None


def get_redis() -> Redis | None:
    global _client
    if not settings.redis_enabled:
        return None
    if _client is None:
        _client = Redis.from_url(
            settings.redis_url,
            encoding="utf-8",
            decode_responses=True,
            socket_connect_timeout=2,
            socket_timeout=2,
        )
    return _client


async def check_redis() -> bool:
    client = get_redis()
    if client is None:
        return True
    try:
        return bool(await client.ping())
    except Exception:
        return False


async def close_redis() -> None:
    global _client
    if _client is not None:
        await _client.aclose()
        _client = None
