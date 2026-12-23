"""Passwords and tokens."""

import hashlib
import secrets
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from uuid import UUID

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


@dataclass(frozen=True)
class AccessClaims:
    user_id: int
    # The session that the token belongs to: the family of its refresh tokens.
    session_id: UUID


def create_access_token(user_id: int, session_id: UUID) -> str:
    now = datetime.now(UTC)
    lifetime = timedelta(minutes=get_settings().access_token_minutes)
    return jwt.encode(
        {"sub": str(user_id), "sid": str(session_id), "iat": now, "exp": now + lifetime},
        derive_key("access-token"),
        algorithm=ALGORITHM,
    )


def read_access_token(token: str) -> AccessClaims | None:
    """None when the token is invalid or expired."""
    try:
        claims = jwt.decode(
            token,
            derive_key("access-token"),
            algorithms=[ALGORITHM],
            options={"require": ["sub", "sid", "exp"]},
        )
        return AccessClaims(int(claims["sub"]), UUID(claims["sid"]))
    except (jwt.InvalidTokenError, ValueError):
        return None


def new_refresh_token() -> str:
    return secrets.token_urlsafe(32)


def hash_token(token: str) -> bytes:
    return hashlib.sha256(token.encode()).digest()
