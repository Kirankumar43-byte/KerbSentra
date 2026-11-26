from __future__ import annotations

import base64
import hashlib
import hmac
import secrets
import struct
import uuid
from datetime import datetime
from typing import Literal
from urllib.parse import quote, urlencode

from sqlalchemy import delete, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.authorization import OBJECT_DENIED
from app.core.config import get_settings
from app.core.errors import AppError
from app.core.rate_limit import get_rate_limiter
from app.core.security import (
    create_mfa_challenge_token,
    decode_mfa_challenge_token,
    verify_password,
)
from app.core.time import utc_now
from app.models import MfaCredential, MfaRecoveryCode, User
from app.schemas.mfa import (
    AdminMfaResetResponse,
    MfaActivationResponse,
    MfaChallengeResponse,
    MfaDisableResponse,
    MfaEnrollResponse,
    MfaRecoveryCodesResponse,
    MfaStatusResponse,
)
from app.services.audit import write_audit
from app.services.auth import AuthResult, issue_session
from app.services.users import get_user_by_id, revoke_user_sessions

settings = get_settings()

_METHOD = "totp"
_SECRET_REF = "jwt_signing_key:mfa:v1"
_ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"
_FORMAT_VERSION = b"v1"
_NONCE_BYTES = 16
_TAG_BYTES = 32
type _FACTOR = Literal["totp", "recovery_code"]


def _totp_code(secret: str, counter: int) -> str:
    key = base64.b32decode(secret + "=" * (-len(secret) % 8))
    digest = hmac.new(key, counter.to_bytes(8, "big"), "sha1").digest()
    offset = digest[-1] & 0x0F
    value = struct.unpack(">I", digest[offset : offset + 4])[0] & 0x7FFFFFFF
    return f"{value % 1_000_000:06d}"


def generate_totp_secret() -> str:
    return base64.b32encode(secrets.token_bytes(20)).decode("ascii").rstrip("=")


def verify_totp(secret: str, code: str, *, now: datetime | None = None) -> bool:
    candidate = code.strip()
    if len(candidate) != 6 or not candidate.isdigit():
        return False
    issued_at = now or utc_now()
    counter = int(issued_at.timestamp()) // settings.mfa_totp_period_seconds
    for step in range(-settings.mfa_totp_skew_steps, settings.mfa_totp_skew_steps + 1):
        if hmac.compare_digest(_totp_code(secret, counter + step), candidate):
            return True
    return False


def build_otpauth_uri(email: str, secret: str) -> str:
    label = f"KERBSENTRA:{quote(email, safe='')}"
    query = urlencode(
        {
            "secret": secret,
            "issuer": "KERBSENTRA",
            "algorithm": "SHA1",
            "digits": 6,
            "period": settings.mfa_totp_period_seconds,
        }
    )
    return f"otpauth://totp/{label}?{query}"


def _derive_key(label: bytes) -> bytes:
    signing_key = settings.jwt_signing_key.get_secret_value().encode("utf-8")
    return hmac.new(signing_key, label, hashlib.sha256).digest()


def _xor(data: bytes, key: bytes, nonce: bytes) -> bytes:
    blocks = (len(data) + 31) // 32
    stream = b"".join(
        hmac.new(key, nonce + index.to_bytes(4, "big"), hashlib.sha256).digest()
        for index in range(blocks)
    )
    return bytes(left ^ right for left, right in zip(data, stream, strict=True))


def encrypt_secret(secret: str) -> str:
    plaintext = secret.encode("ascii")
    nonce = secrets.token_bytes(_NONCE_BYTES)
    ciphertext = _xor(plaintext, _derive_key(b"kerbsentra:mfa:v1:enc"), nonce)
    tag = hmac.new(_derive_key(b"kerbsentra:mfa:v1:mac"), nonce + ciphertext, hashlib.sha256)
    return base64.urlsafe_b64encode(_FORMAT_VERSION + nonce + tag.digest() + ciphertext).decode(
        "ascii"
    )


def _secret_unavailable() -> AppError:
    return AppError(503, "auth.mfa_unavailable", "MFA is temporarily unavailable")


def decrypt_secret(value: str) -> str:
    try:
        raw = base64.urlsafe_b64decode(value.encode("ascii"))
    except (ValueError, UnicodeEncodeError) as exc:
        raise _secret_unavailable() from exc
    minimum = len(_FORMAT_VERSION) + _NONCE_BYTES + _TAG_BYTES
    if len(raw) <= minimum or raw[: len(_FORMAT_VERSION)] != _FORMAT_VERSION:
        raise _secret_unavailable()
    nonce_start = len(_FORMAT_VERSION)
    tag_start = nonce_start + _NONCE_BYTES
    ciphertext_start = tag_start + _TAG_BYTES
    nonce = raw[nonce_start:tag_start]
    tag = raw[tag_start:ciphertext_start]
    ciphertext = raw[ciphertext_start:]
    expected = hmac.new(
        _derive_key(b"kerbsentra:mfa:v1:mac"), nonce + ciphertext, hashlib.sha256
    ).digest()
    if not hmac.compare_digest(tag, expected):
        raise _secret_unavailable()
    plaintext = _xor(ciphertext, _derive_key(b"kerbsentra:mfa:v1:enc"), nonce)
    try:
        return plaintext.decode("ascii")
    except UnicodeDecodeError as exc:
        raise _secret_unavailable() from exc


def generate_recovery_codes() -> list[str]:
    codes: set[str] = set()
    while len(codes) < settings.mfa_recovery_code_count:
        groups = tuple("".join(secrets.choice(_ALPHABET) for _ in range(4)) for _ in range(3))
        codes.add("-".join(groups))
    return sorted(codes)


def hash_recovery_code(code: str) -> str:
    normalized = code.strip().upper().replace("-", "")
    return hashlib.sha256(normalized.encode("utf-8")).hexdigest()


async def get_credential(
    session: AsyncSession,
    user_id: uuid.UUID,
    *,
    statuses: tuple[str, ...] | None = None,
) -> MfaCredential | None:
    query = select(MfaCredential).where(MfaCredential.user_id == user_id)
    if statuses is not None:
        query = query.where(MfaCredential.status.in_(statuses))
    return await session.scalar(query)


async def get_active_credential(session: AsyncSession, user_id: uuid.UUID) -> MfaCredential | None:
    return await get_credential(session, user_id, statuses=("active",))


async def recovery_codes_remaining(session: AsyncSession, user_id: uuid.UUID) -> int:
    count = await session.scalar(
        select(func.count())
        .select_from(MfaRecoveryCode)
        .where(MfaRecoveryCode.user_id == user_id, MfaRecoveryCode.used_at.is_(None))
    )
    return int(count or 0)


def build_challenge_response(user_id: uuid.UUID) -> MfaChallengeResponse:
    token, expires_at = create_mfa_challenge_token(user_id)
    return MfaChallengeResponse(challenge_token=token, expires_at=expires_at)


async def enforce_mfa_rate_limit(
    session: AsyncSession,
    *,
    key: str,
    actor_user_id: uuid.UUID | None,
    source_ip: str | None,
) -> None:
    window = settings.mfa_rate_limit_window_seconds
    allowed = await get_rate_limiter().allow(f"mfa:{key}", settings.mfa_rate_limit_attempts, window)
    if allowed:
        return
    await write_audit(
        session,
        action="ratelimit.exceeded",
        actor_type="user" if actor_user_id is not None else "system",
        actor_user_id=actor_user_id,
        source_ip=source_ip,
        context={"control": "mfa"},
    )
    await session.commit()
    raise AppError(
        429,
        "auth.mfa_rate_limited",
        "too many MFA attempts",
        headers={"Retry-After": str(window)},
    )


async def _audit_failure(
    session: AsyncSession,
    *,
    reason: str,
    actor_user_id: uuid.UUID | None,
    source_ip: str | None,
) -> None:
    await write_audit(
        session,
        action="auth.mfa_challenge_failed",
        actor_type="user" if actor_user_id is not None else "system",
        actor_user_id=actor_user_id,
        target_type="user",
        target_id=actor_user_id,
        source_ip=source_ip,
        context={"reason": reason},
    )
    await session.commit()


def _factor_values(code: str | None, recovery_code: str | None) -> tuple[_FACTOR, str]:
    if code is not None:
        return "totp", code
    if recovery_code is not None:
        return "recovery_code", recovery_code
    raise AppError(400, "auth.mfa_invalid_code", "an MFA code is required")


async def _consume_factor(
    session: AsyncSession,
    *,
    user: User,
    credential: MfaCredential,
    code: str | None,
    recovery_code: str | None,
    source_ip: str | None,
) -> _FACTOR:
    method, value = _factor_values(code, recovery_code)
    now = utc_now()
    if method == "totp":
        secret = decrypt_secret(credential.encrypted_secret)
        if not verify_totp(secret, value, now=now):
            await _audit_failure(
                session,
                reason="invalid_code",
                actor_user_id=user.id,
                source_ip=source_ip,
            )
            raise AppError(401, "auth.mfa_invalid_code", "invalid MFA code")
    else:
        digest = hash_recovery_code(value)
        row = await session.scalar(
            select(MfaRecoveryCode).where(
                MfaRecoveryCode.user_id == user.id,
                MfaRecoveryCode.code_hash == digest,
                MfaRecoveryCode.used_at.is_(None),
            )
        )
        if row is None:
            await _audit_failure(
                session,
                reason="recovery_invalid",
                actor_user_id=user.id,
                source_ip=source_ip,
            )
            raise AppError(401, "auth.mfa_recovery_invalid", "invalid recovery code")
        row.used_at = now
        await write_audit(
            session,
            action="auth.mfa_recovery_used",
            actor_user_id=user.id,
            target_type="user",
            target_id=user.id,
            source_ip=source_ip,
            context={"method": "recovery_code"},
        )
    credential.last_used_at = now
    return method


async def get_status(session: AsyncSession, user_id: uuid.UUID) -> MfaStatusResponse:
    credential = await get_credential(session, user_id)
    user = await get_user_by_id(session, user_id)
    return MfaStatusResponse(
        enabled=credential is not None and credential.status == "active",
        required=user.mfa_required if user is not None else False,
        pending=credential is not None and credential.status == "pending",
        recovery_codes_remaining=await recovery_codes_remaining(session, user_id),
    )


async def start_enrollment(
    session: AsyncSession,
    *,
    user: User,
    password: str | None,
    source_ip: str | None,
) -> MfaEnrollResponse:
    await enforce_mfa_rate_limit(
        session, key=f"enroll:{user.id}", actor_user_id=user.id, source_ip=source_ip
    )
    if await get_active_credential(session, user.id) is not None:
        raise AppError(409, "auth.mfa_enroll_denied", "MFA is already active")
    if password is not None and not verify_password(password, user.password_hash):
        raise AppError(403, "auth.mfa_enroll_denied", "password confirmation failed")

    secret = generate_totp_secret()
    codes = generate_recovery_codes()
    credential = await get_credential(session, user.id)
    if credential is None:
        credential = MfaCredential(id=uuid.uuid4(), user_id=user.id)
        session.add(credential)
    credential.method = _METHOD
    credential.status = "pending"
    credential.encrypted_secret = encrypt_secret(secret)
    credential.secret_ref = _SECRET_REF
    credential.credential_metadata = {
        "algorithm": "SHA1",
        "digits": 6,
        "period": settings.mfa_totp_period_seconds,
    }
    credential.last_used_at = None

    await session.execute(delete(MfaRecoveryCode).where(MfaRecoveryCode.user_id == user.id))
    session.add_all(
        [
            MfaRecoveryCode(
                id=uuid.uuid4(),
                user_id=user.id,
                code_hash=hash_recovery_code(code),
            )
            for code in codes
        ]
    )
    await write_audit(
        session,
        action="auth.mfa_enroll_started",
        actor_user_id=user.id,
        source_ip=source_ip,
        target_type="user",
        target_id=user.id,
        context={"method": _METHOD},
    )
    await session.commit()
    return MfaEnrollResponse(
        secret=secret,
        uri=build_otpauth_uri(user.email, secret),
        recovery_codes=codes,
    )


async def activate(
    session: AsyncSession,
    *,
    user: User,
    code: str,
    source_ip: str | None,
) -> MfaActivationResponse:
    await enforce_mfa_rate_limit(
        session, key=f"activate:{user.id}", actor_user_id=user.id, source_ip=source_ip
    )
    credential = await get_credential(session, user.id, statuses=("pending",))
    if credential is None:
        raise AppError(409, "auth.mfa_enroll_denied", "no pending MFA enrollment")
    secret = decrypt_secret(credential.encrypted_secret)
    if not verify_totp(secret, code):
        await _audit_failure(
            session,
            reason="invalid_code",
            actor_user_id=user.id,
            source_ip=source_ip,
        )
        raise AppError(401, "auth.mfa_invalid_code", "invalid MFA code")

    now = utc_now()
    credential.status = "active"
    credential.last_used_at = now
    user.mfa_enabled = True
    user.mfa_disabled_at = None
    await write_audit(
        session,
        action="auth.mfa_activated",
        actor_user_id=user.id,
        source_ip=source_ip,
        target_type="user",
        target_id=user.id,
        context={"method": _METHOD},
    )
    await session.commit()
    return MfaActivationResponse(required=user.mfa_required)


async def verify_challenge(
    session: AsyncSession,
    *,
    challenge_token: str,
    code: str | None,
    recovery_code: str | None,
    source_ip: str,
    user_agent: str | None,
) -> AuthResult:
    try:
        user_id = decode_mfa_challenge_token(challenge_token)
    except AppError:
        await _audit_failure(
            session,
            reason="challenge_invalid",
            actor_user_id=None,
            source_ip=source_ip,
        )
        raise
    await enforce_mfa_rate_limit(
        session,
        key=f"challenge:{source_ip}",
        actor_user_id=user_id,
        source_ip=source_ip,
    )
    user = await get_user_by_id(session, user_id)
    credential = await get_active_credential(session, user_id)
    if user is None or user.disabled_at is not None or credential is None:
        await _audit_failure(
            session,
            reason="challenge_invalid",
            actor_user_id=user_id,
            source_ip=source_ip,
        )
        raise AppError(401, "auth.mfa_challenge_expired", "MFA challenge is no longer valid")

    await _consume_factor(
        session,
        user=user,
        credential=credential,
        code=code,
        recovery_code=recovery_code,
        source_ip=source_ip,
    )
    return await issue_session(
        session,
        user=user,
        client_ip=source_ip,
        user_agent=user_agent,
    )


async def disable(
    session: AsyncSession,
    *,
    user: User,
    password: str,
    code: str | None,
    recovery_code: str | None,
    source_ip: str | None,
) -> MfaDisableResponse:
    await enforce_mfa_rate_limit(
        session, key=f"disable:{user.id}", actor_user_id=user.id, source_ip=source_ip
    )
    if user.mfa_required:
        raise AppError(403, "auth.mfa_disable_denied", "MFA is required by an administrator")
    if not verify_password(password, user.password_hash):
        await _audit_failure(
            session,
            reason="password_invalid",
            actor_user_id=user.id,
            source_ip=source_ip,
        )
        raise AppError(403, "auth.mfa_disable_denied", "password confirmation failed")
    credential = await get_active_credential(session, user.id)
    if credential is None:
        raise AppError(409, "auth.mfa_disable_denied", "MFA is not active")

    await _consume_factor(
        session,
        user=user,
        credential=credential,
        code=code,
        recovery_code=recovery_code,
        source_ip=source_ip,
    )
    now = utc_now()
    credential.status = "disabled"
    credential.encrypted_secret = ""
    credential.secret_ref = ""
    credential.credential_metadata = {}
    credential.updated_at = now
    user.mfa_enabled = False
    user.mfa_disabled_at = now
    await session.execute(delete(MfaRecoveryCode).where(MfaRecoveryCode.user_id == user.id))
    await write_audit(
        session,
        action="auth.mfa_disabled",
        actor_user_id=user.id,
        source_ip=source_ip,
        target_type="user",
        target_id=user.id,
        context={"method": _METHOD},
    )
    await session.commit()
    return MfaDisableResponse()


async def regenerate_recovery_codes(
    session: AsyncSession,
    *,
    user: User,
    code: str | None,
    recovery_code: str | None,
    source_ip: str | None,
) -> MfaRecoveryCodesResponse:
    await enforce_mfa_rate_limit(
        session, key=f"recovery:{user.id}", actor_user_id=user.id, source_ip=source_ip
    )
    credential = await get_active_credential(session, user.id)
    if credential is None:
        raise AppError(409, "auth.mfa_invalid_code", "MFA is not active")
    await _consume_factor(
        session,
        user=user,
        credential=credential,
        code=code,
        recovery_code=recovery_code,
        source_ip=source_ip,
    )
    codes = generate_recovery_codes()
    await session.execute(delete(MfaRecoveryCode).where(MfaRecoveryCode.user_id == user.id))
    session.add_all(
        [
            MfaRecoveryCode(
                id=uuid.uuid4(),
                user_id=user.id,
                code_hash=hash_recovery_code(code_value),
            )
            for code_value in codes
        ]
    )
    await session.commit()
    return MfaRecoveryCodesResponse(
        recovery_codes=codes,
        recovery_codes_remaining=len(codes),
    )


async def reset_for_admin(
    session: AsyncSession,
    *,
    actor: User,
    target: User,
    require_mfa: bool,
    source_ip: str | None,
) -> AdminMfaResetResponse:
    await enforce_mfa_rate_limit(
        session, key=f"admin_reset:{actor.id}", actor_user_id=actor.id, source_ip=source_ip
    )
    if actor.id == target.id:
        raise AppError(403, OBJECT_DENIED, "you cannot reset your own MFA")

    credential = await get_credential(session, target.id)
    active = credential is not None and credential.status == "active"
    now = utc_now()
    revoked_sessions = 0
    if require_mfa:
        if not active:
            raise AppError(409, "auth.mfa_reset_denied", "target has no active MFA credential")
        target.mfa_required = True
        target.mfa_enabled = True
        context: dict[str, object] = {"mode": "require", "mfa_required": True}
    else:
        if credential is not None:
            credential.status = "disabled"
            credential.encrypted_secret = ""
            credential.secret_ref = ""
            credential.credential_metadata = {}
            credential.last_used_at = None
            credential.updated_at = now
        await session.execute(delete(MfaRecoveryCode).where(MfaRecoveryCode.user_id == target.id))
        revoked_sessions = await revoke_user_sessions(session, user_id=target.id, revoked_at=now)
        target.mfa_enabled = False
        target.mfa_required = False
        target.mfa_disabled_at = now
        context = {
            "mode": "reset",
            "mfa_required": False,
            "revoked_sessions": revoked_sessions,
        }

    await write_audit(
        session,
        action="auth.mfa_reset",
        actor_user_id=actor.id,
        source_ip=source_ip,
        target_type="user",
        target_id=target.id,
        context=context,
    )
    await session.commit()
    return AdminMfaResetResponse(
        user_id=target.id,
        enabled=target.mfa_enabled,
        required=target.mfa_required,
        pending=False,
        recovery_codes_remaining=await recovery_codes_remaining(session, target.id),
        revoked_sessions=revoked_sessions,
    )
