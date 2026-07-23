import hashlib
from datetime import UTC, datetime, timedelta
from uuid import uuid4

import jwt
from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerifyMismatchError

from app.core.config import get_settings

password_hasher = PasswordHasher()
ALGORITHM = "HS256"


def validate_password(password: str) -> str:
    if len(password) < 12:
        raise ValueError("Password must contain at least 12 characters")
    categories = (
        any(character.islower() for character in password),
        any(character.isupper() for character in password),
        any(character.isdigit() for character in password),
        any(not character.isalnum() for character in password),
    )
    if sum(categories) < 3:
        raise ValueError(
            "Password must use at least three of: lowercase, uppercase, number, symbol"
        )
    return password


def hash_password(password: str) -> str:
    return password_hasher.hash(validate_password(password))


def verify_password(password: str, password_hash: str) -> bool:
    try:
        return password_hasher.verify(password_hash, password)
    except (InvalidHashError, VerifyMismatchError):
        return False


def create_access_token(*, user_id: str, tenant_id: str) -> str:
    settings = get_settings()
    now = datetime.now(UTC)
    payload = {
        "sub": user_id,
        "tenant_id": tenant_id,
        "type": "access",
        "jti": str(uuid4()),
        "iat": now,
        "exp": now + timedelta(minutes=settings.access_token_minutes),
        "iss": settings.token_issuer,
        "aud": settings.token_audience,
    }
    return jwt.encode(payload, settings.secret_key, algorithm=ALGORITHM)


def create_refresh_token(
    *, user_id: str, tenant_id: str, family_id: str | None = None
) -> tuple[str, datetime, str]:
    settings = get_settings()
    now = datetime.now(UTC)
    expires_at = now + timedelta(days=settings.refresh_token_days)
    token_family_id = family_id or str(uuid4())
    payload = {
        "sub": user_id,
        "tenant_id": tenant_id,
        "type": "refresh",
        "family_id": token_family_id,
        "jti": str(uuid4()),
        "iat": now,
        "exp": expires_at,
        "iss": settings.token_issuer,
        "aud": settings.token_audience,
    }
    token = jwt.encode(payload, settings.secret_key, algorithm=ALGORITHM)
    return token, expires_at, token_family_id


def decode_token(token: str, expected_type: str) -> dict[str, object]:
    settings = get_settings()
    payload = jwt.decode(
        token,
        settings.secret_key,
        algorithms=[ALGORITHM],
        audience=settings.token_audience,
        issuer=settings.token_issuer,
        options={"require": ["sub", "tenant_id", "type", "jti", "iat", "exp", "iss", "aud"]},
    )
    if payload.get("type") != expected_type:
        raise jwt.InvalidTokenError("Incorrect token type")
    if expected_type == "refresh" and "family_id" not in payload:
        raise jwt.InvalidTokenError("Refresh token family is missing")
    return payload


def token_digest(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()
