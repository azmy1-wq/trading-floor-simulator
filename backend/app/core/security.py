"""Passwords and tokens."""

import hashlib
import secrets
from datetime import UTC, datetime, timedelta

import jwt
from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError

from app.core.config import get_settings
from app.core.encryption import derive_key

ALGORITHM = "HS256"

_hasher = PasswordHasher()  # Argon2id
# Verified when the account does not exist, so that both cases take the same time.
_UNUSED_HASH = _hasher.hash(secrets.token_urlsafe(16))


def hash_password(password: str) -> str:
    return _hasher.hash(password)


def verify_password(password: str, password_hash: str | None) -> bool:
    try:
        matches = _hasher.verify(password_hash or _UNUSED_HASH, password)
    except (VerificationError, InvalidHashError):
        return False
    return matches and password_hash is not None


def create_access_token(user_id: int) -> str:
    now = datetime.now(UTC)
    lifetime = timedelta(minutes=get_settings().access_token_minutes)
    return jwt.encode(
        {"sub": str(user_id), "iat": now, "exp": now + lifetime},
        derive_key("access-token"),
        algorithm=ALGORITHM,
    )


def read_access_token(token: str) -> int | None:
    """Return the user's id, or None when the token is invalid or expired."""
    try:
        claims = jwt.decode(
            token,
            derive_key("access-token"),
            algorithms=[ALGORITHM],
            options={"require": ["sub", "exp"]},
        )
        return int(claims["sub"])
    except (jwt.InvalidTokenError, ValueError):
        return None


def new_refresh_token() -> str:
    return secrets.token_urlsafe(32)


def hash_token(token: str) -> bytes:
    return hashlib.sha256(token.encode()).digest()
