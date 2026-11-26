from __future__ import annotations

import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, SecretStr, model_validator


def _require_one_factor(code: str | None, recovery_code: str | None) -> None:
    if (code is None) == (recovery_code is None):
        raise ValueError("provide exactly one of code or recovery_code")


class MfaStatusResponse(BaseModel):
    enabled: bool
    required: bool
    pending: bool
    recovery_codes_remaining: int


class MfaEnrollRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    password: SecretStr | None = Field(default=None, min_length=1, max_length=1024)


class MfaEnrollResponse(BaseModel):
    method: Literal["totp"] = "totp"
    status: Literal["pending"] = "pending"
    secret: str
    uri: str
    recovery_codes: list[str]


class MfaActivateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    code: str = Field(min_length=6, max_length=6, pattern=r"^\d{6}$")


class MfaActivationResponse(BaseModel):
    enabled: Literal[True] = True
    required: bool
    pending: Literal[False] = False


class MfaChallengeRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    challenge_token: str = Field(min_length=1, max_length=4096)
    code: str | None = Field(default=None, min_length=6, max_length=6, pattern=r"^\d{6}$")
    recovery_code: str | None = Field(default=None, min_length=8, max_length=32)

    @model_validator(mode="after")
    def ensure_factor(self) -> MfaChallengeRequest:
        _require_one_factor(self.code, self.recovery_code)
        return self


class MfaChallengeResponse(BaseModel):
    mfa_required: Literal[True] = True
    challenge_token: str
    expires_at: datetime
    allowed_methods: list[Literal["totp", "recovery_code"]] = Field(
        default_factory=lambda: ["totp", "recovery_code"]
    )


class MfaDisableRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    password: SecretStr = Field(min_length=1, max_length=1024)
    code: str | None = Field(default=None, min_length=6, max_length=6, pattern=r"^\d{6}$")
    recovery_code: str | None = Field(default=None, min_length=8, max_length=32)

    @model_validator(mode="after")
    def ensure_factor(self) -> MfaDisableRequest:
        _require_one_factor(self.code, self.recovery_code)
        return self


class MfaDisableResponse(BaseModel):
    enabled: Literal[False] = False
    disabled: Literal[True] = True


class MfaRecoveryRegenerateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    code: str | None = Field(default=None, min_length=6, max_length=6, pattern=r"^\d{6}$")
    recovery_code: str | None = Field(default=None, min_length=8, max_length=32)

    @model_validator(mode="after")
    def ensure_factor(self) -> MfaRecoveryRegenerateRequest:
        _require_one_factor(self.code, self.recovery_code)
        return self


class MfaRecoveryCodesResponse(BaseModel):
    recovery_codes: list[str]
    recovery_codes_remaining: int


class AdminMfaResetRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    reason: str = Field(min_length=3, max_length=255)
    require_mfa: bool = False


class AdminMfaResetResponse(BaseModel):
    user_id: uuid.UUID
    enabled: bool
    required: bool
    pending: bool
    recovery_codes_remaining: int
    revoked_sessions: int
