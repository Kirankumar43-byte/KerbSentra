from __future__ import annotations

from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from starlette.middleware.trustedhost import TrustedHostMiddleware

from app.api.v1.router import api_router
from app.core.config import get_settings
from app.core.db import dispose_engine
from app.core.errors import register_exception_handlers
from app.core.logging import configure_logging
from app.core.middleware import RequestIDMiddleware, SecurityHeadersMiddleware
from app.core.rate_limit import close_rate_limiter
from app.core.redis import close_redis

settings = get_settings()
configure_logging(settings.log_level)


@asynccontextmanager
async def lifespan(_app: FastAPI) -> AsyncGenerator[None, None]:
    yield
    await close_rate_limiter()
    await close_redis()
    await dispose_engine()


docs_enabled = settings.api_docs_enabled
app = FastAPI(
    title=settings.api_title,
    description=(
        "KERBSENTRA identity threat intelligence API. Operator authentication and "
        "administration, private collector ingestion, normalized event search, telemetry "
        "health, deterministic detections, identity analytics, optional AI investigations, "
        "incidents/evidence, simulation-only response, threat intelligence, and detection "
        "workbench are implemented. Live response and external providers remain unconfigured."
    ),
    version=settings.api_version,
    lifespan=lifespan,
    docs_url="/docs" if docs_enabled else None,
    redoc_url=None,
    openapi_url="/openapi.json" if docs_enabled else None,
)

app.add_middleware(SecurityHeadersMiddleware)
app.add_middleware(RequestIDMiddleware)

if settings.trusted_host_list:
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=settings.trusted_host_list)

if settings.cors_origin_list:
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,
        allow_credentials=True,
        allow_methods=["GET", "POST", "PATCH", "DELETE", "OPTIONS"],
        allow_headers=["Authorization", "Content-Type", settings.csrf_header_name, "X-Request-ID"],
        expose_headers=["X-Request-ID"],
    )

register_exception_handlers(app)
app.include_router(api_router)
