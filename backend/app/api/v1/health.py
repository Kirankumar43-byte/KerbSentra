from __future__ import annotations

from fastapi import APIRouter, Response

from app.core.config import get_settings
from app.core.db import check_database
from app.core.redis import check_redis
from app.schemas.common import HealthResponse, ReadyResponse

settings = get_settings()
router = APIRouter(tags=["health"])


@router.get("/health", response_model=HealthResponse)
async def health() -> HealthResponse:
    return HealthResponse(service=settings.app_name, version=settings.api_version)


@router.get("/ready", response_model=ReadyResponse)
async def ready(response: Response) -> ReadyResponse:
    database_ok = await check_database()
    redis_ok = await check_redis() if settings.redis_enabled else True
    checks = {
        "database": "up" if database_ok else "down",
        "redis": "disabled" if not settings.redis_enabled else ("up" if redis_ok else "down"),
    }
    is_ready = database_ok and redis_ok
    if not is_ready:
        response.status_code = 503
        response.headers["Retry-After"] = "5"
    return ReadyResponse(status="ready" if is_ready else "not_ready", checks=checks)
