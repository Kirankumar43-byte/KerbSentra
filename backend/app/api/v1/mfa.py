from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, Request, Response
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import Principal, client_ip, get_current_principal, user_agent
from app.api.v1.auth import set_refresh_cookie
from app.core.db import get_session
from app.schemas.auth import TokenResponse
from app.schemas.mfa import (
    MfaActivateRequest,
    MfaActivationResponse,
    MfaChallengeRequest,
    MfaDisableRequest,
    MfaDisableResponse,
    MfaEnrollRequest,
    MfaEnrollResponse,
    MfaRecoveryCodesResponse,
    MfaRecoveryRegenerateRequest,
    MfaStatusResponse,
)
from app.services.mfa import (
    activate,
    disable,
    get_status,
    regenerate_recovery_codes,
    start_enrollment,
    verify_challenge,
)

router = APIRouter(prefix="/auth/mfa", tags=["mfa"])


@router.get("/status", response_model=MfaStatusResponse)
async def mfa_status_route(
    principal: Annotated[Principal, Depends(get_current_principal)],
    session: Annotated[AsyncSession, Depends(get_session)],
) -> MfaStatusResponse:
    return await get_status(session, principal.user.id)


@router.post("/enroll", response_model=MfaEnrollResponse)
async def mfa_enroll_route(
    payload: MfaEnrollRequest,
    request: Request,
    principal: Annotated[Principal, Depends(get_current_principal)],
    session: Annotated[AsyncSession, Depends(get_session)],
) -> MfaEnrollResponse:
    return await start_enrollment(
        session,
        user=principal.user,
        password=payload.password.get_secret_value() if payload.password else None,
        source_ip=client_ip(request),
    )


@router.post("/activate", response_model=MfaActivationResponse)
async def mfa_activate_route(
    payload: MfaActivateRequest,
    request: Request,
    principal: Annotated[Principal, Depends(get_current_principal)],
    session: Annotated[AsyncSession, Depends(get_session)],
) -> MfaActivationResponse:
    return await activate(
        session,
        user=principal.user,
        code=payload.code,
        source_ip=client_ip(request),
    )


@router.post("/challenge", response_model=TokenResponse)
async def mfa_challenge_route(
    payload: MfaChallengeRequest,
    request: Request,
    response: Response,
    session: Annotated[AsyncSession, Depends(get_session)],
) -> TokenResponse:
    result = await verify_challenge(
        session,
        challenge_token=payload.challenge_token,
        code=payload.code,
        recovery_code=payload.recovery_code,
        source_ip=client_ip(request),
        user_agent=user_agent(request),
    )
    set_refresh_cookie(response, result.refresh_token)
    return TokenResponse(
        access_token=result.access_token,
        expires_in=result.expires_in,
        csrf_token=result.csrf_token,
        user=result.user,
    )


@router.post("/disable", response_model=MfaDisableResponse)
async def mfa_disable_route(
    payload: MfaDisableRequest,
    request: Request,
    principal: Annotated[Principal, Depends(get_current_principal)],
    session: Annotated[AsyncSession, Depends(get_session)],
) -> MfaDisableResponse:
    return await disable(
        session,
        user=principal.user,
        password=payload.password.get_secret_value(),
        code=payload.code,
        recovery_code=payload.recovery_code,
        source_ip=client_ip(request),
    )


@router.post("/recovery-codes/regenerate", response_model=MfaRecoveryCodesResponse)
async def mfa_regenerate_route(
    payload: MfaRecoveryRegenerateRequest,
    request: Request,
    principal: Annotated[Principal, Depends(get_current_principal)],
    session: Annotated[AsyncSession, Depends(get_session)],
) -> MfaRecoveryCodesResponse:
    return await regenerate_recovery_codes(
        session,
        user=principal.user,
        code=payload.code,
        recovery_code=payload.recovery_code,
        source_ip=client_ip(request),
    )
