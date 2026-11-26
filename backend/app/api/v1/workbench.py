from __future__ import annotations

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Query, Request
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import Principal, client_ip, require_audited_permission
from app.core.db import get_session
from app.core.permissions import PermissionName
from app.schemas.workbench import (
    DetectionWorkbenchResponse,
    FeedbackReviewCreateRequest,
    FeedbackReviewListResponse,
    FeedbackReviewView,
)
from app.services.workbench import build_workbench, list_feedback_reviews, record_feedback_review

router = APIRouter(prefix="/detection-workbench", tags=["detections"])
feedback_router = APIRouter(prefix="/detection-feedback", tags=["detections"])


@router.get("", response_model=DetectionWorkbenchResponse)
async def workbench_route(
    _rules: Annotated[
        Principal,
        Depends(
            require_audited_permission(PermissionName.RULES_READ.value, "workbench.rules_denied")
        ),
    ],
    _telemetry: Annotated[
        Principal,
        Depends(
            require_audited_permission(
                PermissionName.TELEMETRY_READ.value, "workbench.telemetry_denied"
            )
        ),
    ],
    session: Annotated[AsyncSession, Depends(get_session)],
) -> DetectionWorkbenchResponse:
    return await build_workbench(session)


@feedback_router.get("/reviews", response_model=FeedbackReviewListResponse)
async def reviews_route(
    _principal: Annotated[
        Principal,
        Depends(
            require_audited_permission(PermissionName.RULES_READ.value, "workbench.reviews_denied")
        ),
    ],
    session: Annotated[AsyncSession, Depends(get_session)],
    limit: Annotated[int, Query(ge=1, le=200)] = 100,
    cursor: str | None = None,
) -> FeedbackReviewListResponse:
    return await list_feedback_reviews(session, limit=limit, cursor=cursor)


@feedback_router.post("/{feedback_id}/review", response_model=FeedbackReviewView)
async def review_route(
    feedback_id: uuid.UUID,
    payload: FeedbackReviewCreateRequest,
    request: Request,
    principal: Annotated[
        Principal,
        Depends(
            require_audited_permission(
                PermissionName.RULES_WRITE.value, "workbench.review_write_denied"
            )
        ),
    ],
    session: Annotated[AsyncSession, Depends(get_session)],
) -> FeedbackReviewView:
    return await record_feedback_review(
        session,
        feedback_id=feedback_id,
        payload=payload,
        reviewer_id=principal.user.id,
        source_ip=client_ip(request),
    )
