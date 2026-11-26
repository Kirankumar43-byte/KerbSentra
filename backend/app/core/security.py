from __future__ import annotations

import hashlib
import hmac
import secrets
import uuid
from datetime import datetime, timedelta
from functools import lru_cache
from typing import Any

import jwt
from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError, VerifyMismatchError

from app.core.config import get_settings
from app.core.errors import AppError
from app.core.time import utc_now

settings = get_settings()
_password_hasher = PasswordHasher()
_REQUIRED_JWT_CLAIMS = ("sub", "sid", "typ", "iat", "exp", "iss", "aud")
_MFA_CHALLENGE_CLAIMS = ("sub", "typ", "iat", "exp", "iss", "aud")


def hash_password(password: str) -> str:
    return _password_hasher.hash(password)


def verify_password(password: str, password_hash: str) -> bool:
    try:
        return _password_hasher.verify(password_hash, password)
    except (VerifyMismatchError, VerificationError, InvalidHashError):
        return False


def password_needs_rehash(password_hash: str) -> bool:
    try:
        return _password_hasher.check_needs_rehash(password_hash)
    except InvalidHashError:
        return True


@lru_cache(maxsize=1)
def dummy_password_hash() -> str:
    return _password_hasher.hash(secrets.token_urlsafe(32))


def hash_token(raw_token: str) -> str:
    return hashlib.sha256(raw_token.encode("utf-8")).hexdigest()


def token_hash_matches(raw_token: str, expected_hash: str) -> bool:
    return hmac.compare_digest(hash_token(raw_token), expected_hash)


def generate_refresh_token() -> str:
    return secrets.token_urlsafe(48)


def generate_csrf_token() -> str:
    return secrets.token_urlsafe(32)


def create_access_token(
    user_id: uuid.UUID,
    session_id: uuid.UUID,
    *,
    now: datetime | None = None,
) -> tuple[str, int]:
    issued_at = now or utc_now()
    expires_at = issued_at + timedelta(seconds=settings.access_token_ttl_seconds)
    payload = {
        "sub": str(user_id),
        "sid": str(session_id),
        "typ": "access",
        "iat": issued_at,
        "exp": expires_at,
        "iss": settings.jwt_issuer,
        "aud": settings.jwt_audience,
    }
    token = jwt.encode(
        payload,
        settings.jwt_signing_key.get_secret_value(),
        algorithm=settings.jwt_algorithm,
    )
    return token, settings.access_token_ttl_seconds


def decode_access_token(token: str) -> tuple[uuid.UUID, uuid.UUID]:
    try:
        payload: dict[str, Any] = jwt.decode(
            token,
            settings.jwt_signing_key.get_secret_value(),
            algorithms=[settings.jwt_algorithm],
            audience=settings.jwt_audience,
            issuer=settings.jwt_issuer,
            options={"require": list(_REQUIRED_JWT_CLAIMS)},
        )
    except jwt.PyJWTError as exc:
        raise AppError(
            401,
            "auth.token_invalid",
            "authentication is required",
            headers={"WWW-Authenticate": "Bearer"},
        ) from exc

    if payload.get("typ") != "access":
        raise AppError(
            401,
            "auth.token_invalid",
            "authentication is required",
            headers={"WWW-Authenticate": "Bearer"},
        )

    try:
        return uuid.UUID(str(payload["sub"])), uuid.UUID(str(payload["sid"]))
    except (KeyError, ValueError) as exc:
        raise AppError(
            401,
            "auth.token_invalid",
            "authentication is required",
            headers={"WWW-Authenticate": "Bearer"},
        ) from exc


def create_mfa_challenge_token(
    user_id: uuid.UUID,
    *,
    now: datetime | None = None,
) -> tuple[str, datetime]:
    issued_at = now or utc_now()
    expires_at = issued_at + timedelta(seconds=settings.mfa_challenge_ttl_seconds)
    payload = {
        "sub": str(user_id),
        "typ": "mfa_challenge",
        "iat": issued_at,
        "exp": expires_at,
        "iss": settings.jwt_issuer,
        "aud": settings.jwt_audience,
    }
    token = jwt.encode(
        payload,
        settings.jwt_signing_key.get_secret_value(),
        algorithm=settings.jwt_algorithm,
    )
    return token, expires_at


def decode_mfa_challenge_token(token: str) -> uuid.UUID:
    error = AppError(
        401,
        "auth.mfa_challenge_expired",
        "MFA challenge is no longer valid",
    )
    try:
        payload: dict[str, Any] = jwt.decode(
            token,
            settings.jwt_signing_key.get_secret_value(),
            algorithms=[settings.jwt_algorithm],
            audience=settings.jwt_audience,
            issuer=settings.jwt_issuer,
            options={"require": list(_MFA_CHALLENGE_CLAIMS)},
        )
    except jwt.PyJWTError as exc:
        raise error from exc

    if payload.get("typ") != "mfa_challenge":
        raise error
    try:
        return uuid.UUID(str(payload["sub"]))
    except (KeyError, ValueError) as exc:
        raise error from exc
