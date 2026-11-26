from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, Request, Response
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import Principal, client_ip, get_current_principal, user_agent
from app.core.config import get_settings
from app.core.db import get_session
from app.core.errors import AppError
from app.schemas.auth import LoginRequest, MessageResponse, TokenResponse, UserView
from app.schemas.mfa import MfaChallengeResponse
from app.services.auth import login, logout, refresh
from app.services.users import build_user_view

settings = get_settings()
router = APIRouter(prefix="/auth", tags=["authentication"])
_COOKIE_PATH = "/api/v1/auth"


def set_refresh_cookie(response: Response, raw_token: str) -> None:
    response.set_cookie(
        key=settings.auth_cookie_name,
        value=raw_token,
        max_age=settings.refresh_token_ttl_seconds,
        httponly=True,
        secure=settings.auth_cookie_secure,
        samesite=settings.auth_cookie_samesite,
        path=_COOKIE_PATH,
    )


def _delete_refresh_cookie(response: Response) -> None:
    response.delete_cookie(
        key=settings.auth_cookie_name,
        secure=settings.auth_cookie_secure,
        httponly=True,
        samesite=settings.auth_cookie_samesite,
        path=_COOKIE_PATH,
    )


@router.post("/login", response_model=TokenResponse | MfaChallengeResponse)
async def login_route(
    payload: LoginRequest,
    request: Request,
    response: Response,
    session: Annotated[AsyncSession, Depends(get_session)],
) -> TokenResponse | MfaChallengeResponse:
    result = await login(
        session,
        email=str(payload.email),
        password=payload.password.get_secret_value(),
        client_ip=client_ip(request),
        user_agent=user_agent(request),
    )
    if isinstance(result, MfaChallengeResponse):
        return result
    set_refresh_cookie(response, result.refresh_token)
    return TokenResponse(
        access_token=result.access_token,
        expires_in=result.expires_in,
        csrf_token=result.csrf_token,
        user=result.user,
    )


@router.post("/refresh", response_model=TokenResponse)
async def refresh_route(
    request: Request,
    response: Response,
    session: Annotated[AsyncSession, Depends(get_session)],
) -> TokenResponse:
    raw_refresh = request.cookies.get(settings.auth_cookie_name)
    if not raw_refresh:
        raise AppError(401, "auth.refresh_invalid", "refresh is not valid")
    csrf_token = request.headers.get(settings.csrf_header_name)
    result = await refresh(
        session,
        refresh_token=raw_refresh,
        csrf_token=csrf_token,
        client_ip=client_ip(request),
        user_agent=user_agent(request),
    )
    set_refresh_cookie(response, result.refresh_token)
    return TokenResponse(
        access_token=result.access_token,
        expires_in=result.expires_in,
        csrf_token=result.csrf_token,
        user=result.user,
    )


@router.post("/logout", response_model=MessageResponse)
async def logout_route(
    request: Request,
    response: Response,
    principal: Annotated[Principal, Depends(get_current_principal)],
    session: Annotated[AsyncSession, Depends(get_session)],
) -> MessageResponse:
    await logout(
        session,
        user_id=principal.user.id,
        family_id=principal.auth_session.family_id,
        client_ip=client_ip(request),
    )
    _delete_refresh_cookie(response)
    return MessageResponse(status="logged_out", message="session revoked")


@router.get("/me", response_model=UserView)
async def me_route(
    principal: Annotated[Principal, Depends(get_current_principal)],
    session: Annotated[AsyncSession, Depends(get_session)],
) -> UserView:
    return await build_user_view(session, principal.user)
