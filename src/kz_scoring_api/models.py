import re
from typing import Any

from pydantic import BaseModel, Field, field_validator

IIN_PATTERN = re.compile(r"^\d{12}$")
PHONE_PATTERN = re.compile(r"^\d{6,15}$")
# AGG-170: SUBS_KEY_SHA256 — 32-byte SHA-256 hex, lowercase. Clients
# that already hold the pre-hashed form (same scheme the replica was
# published with) pass it through as `phone_sha256_salt`.
PHONE_SHA256_PATTERN = re.compile(r"^[0-9a-f]{64}$")


def _validate_phone(v: str | None) -> str | None:
    if v is None or v == "":
        return None
    if not PHONE_PATTERN.match(v):
        raise ValueError("phone must be msisdn without '+' (6-15 digits)")
    return v


def _validate_phone_sha256(v: str | None) -> str | None:
    if v is None or v == "":
        return None
    if not PHONE_SHA256_PATTERN.match(v):
        raise ValueError(
            "phone_sha256_salt must be 64 lowercase hex chars (SHA-256)"
        )
    return v


class LookupRequest(BaseModel):
    iin: str
    phone: str | None = None
    # AGG-170: alternative forms for /multi callers that already hold
    # the `+7`-prefixed msisdn or the SUBS_KEY_SHA256 hash directly.
    # Precedence on resolution (in `lookup._resolve_phone_hash`):
    # phone_sha256_salt > phone_plus > phone.
    phone_plus: str | None = None
    phone_sha256_salt: str | None = None

    @field_validator("iin")
    @classmethod
    def _v_iin(cls, v: str) -> str:
        if not IIN_PATTERN.match(v):
            raise ValueError("iin must be exactly 12 digits")
        return v

    @field_validator("phone")
    @classmethod
    def _v_phone(cls, v: str | None) -> str | None:
        return _validate_phone(v)

    @field_validator("phone_plus")
    @classmethod
    def _v_phone_plus(cls, v: str | None) -> str | None:
        return _validate_phone(v)

    @field_validator("phone_sha256_salt")
    @classmethod
    def _v_phone_hash(cls, v: str | None) -> str | None:
        return _validate_phone_sha256(v)


FeatureRow = dict[str, Any]


class MultiInputItem(BaseModel):
    iin: str = Field(...)
    phone: str | None = None
    phone_plus: str | None = None
    phone_sha256_salt: str | None = None

    @field_validator("iin")
    @classmethod
    def _v_iin(cls, v: str) -> str:
        if not IIN_PATTERN.match(v):
            raise ValueError("iin must be exactly 12 digits")
        return v

    @field_validator("phone")
    @classmethod
    def _v_phone(cls, v: str | None) -> str | None:
        return _validate_phone(v)

    @field_validator("phone_plus")
    @classmethod
    def _v_phone_plus(cls, v: str | None) -> str | None:
        return _validate_phone(v)

    @field_validator("phone_sha256_salt")
    @classmethod
    def _v_phone_hash(cls, v: str | None) -> str | None:
        return _validate_phone_sha256(v)
