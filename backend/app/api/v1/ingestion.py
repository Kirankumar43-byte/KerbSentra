from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, Header, Request
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import client_ip
from app.core.config import get_settings
from app.core.db import get_session
from app.core.errors import AppError
from app.schemas.ingestion import IngestionBatchRequest, IngestionBatchResponse
from app.services.ingestion import ingest_batch, verify_collector_token

settings = get_settings()
router = APIRouter(prefix="/ingestion", tags=["ingestion"])


async def enforce_body_limit(request: Request) -> None:
    stated_length = request.headers.get("content-length")
    if stated_length is not None:
        try:
            if int(stated_length) > settings.ingestion_max_body_bytes:
                raise AppError(
                    413,
                    "ingestion.body_too_large",
                    "request body exceeds the configured limit",
                )
        except ValueError as exc:
            raise AppError(
                400, "ingestion.invalid_content_length", "invalid Content-Length"
            ) from exc
    body = await request.body()
    if len(body) > settings.ingestion_max_body_bytes:
        raise AppError(
            413,
            "ingestion.body_too_large",
            "request body exceeds the configured limit",
        )


async def require_collector(
    token: Annotated[str | None, Header(alias="X-Collector-Token")] = None,
) -> None:
    verify_collector_token(token)


@router.post("/events", response_model=IngestionBatchResponse, status_code=201)
async def ingest_events_route(
    payload: IngestionBatchRequest,
    request: Request,
    _collector: Annotated[None, Depends(require_collector)],
    _body_limit: Annotated[None, Depends(enforce_body_limit)],
    session: Annotated[AsyncSession, Depends(get_session)],
    idempotency_key: Annotated[
        str | None, Header(alias="Idempotency-Key", min_length=1, max_length=200)
    ] = None,
) -> IngestionBatchResponse:
    return await ingest_batch(
        session,
        payload,
        batch_key=idempotency_key,
        client_ip=client_ip(request),
    )
