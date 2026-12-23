"""Encryption of personal data, and the keys used by the application.

Three independent keys are derived from one master secret, which is kept
outside the database. Losing the secret makes encrypted data unreadable.
"""

import hashlib
import hmac
import os
import secrets
from functools import lru_cache
from typing import Any

from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.hashes import SHA256
from cryptography.hazmat.primitives.kdf.hkdf import HKDF
from sqlalchemy import Dialect, LargeBinary
from sqlalchemy.types import TypeDecorator

from app.core.config import get_settings

NONCE_BYTES = 12


@lru_cache
def master_secret() -> bytes:
    settings = get_settings()
    if settings.app_secret is not None:
        secret = settings.app_secret.get_secret_value()
    else:
        path = settings.app_secret_file
        if not path.exists():
            # A new secret could not read the data of an existing database.
            if settings.environment == "production":
                raise RuntimeError(f"Production needs APP_SECRET, or a secret in {path}.")
            # Mode 0600: readable by the application account only.
            descriptor = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
            with os.fdopen(descriptor, "w") as file:
                file.write(secrets.token_urlsafe(48))
        secret = path.read_text().strip()
    if len(secret) < 32:
        raise RuntimeError("The application secret must have at least 32 characters.")
    return secret.encode()


@lru_cache
def derive_key(purpose: str) -> bytes:
    return HKDF(algorithm=SHA256(), length=32, salt=None, info=purpose.encode()).derive(
        master_secret()
    )


def encrypt_bytes(data: bytes, context: str) -> bytes:
    """AES-256-GCM. The context ties the value to its column."""
    nonce = os.urandom(NONCE_BYTES)
    return nonce + AESGCM(derive_key("encryption")).encrypt(nonce, data, context.encode())


def decrypt_bytes(data: bytes, context: str) -> bytes:
    """Fails when the value was not written by this application."""
    nonce, ciphertext = data[:NONCE_BYTES], data[NONCE_BYTES:]
    return AESGCM(derive_key("encryption")).decrypt(nonce, ciphertext, context.encode())


def encrypt(text: str, context: str) -> bytes:
    return encrypt_bytes(text.encode(), context)


def decrypt(data: bytes, context: str) -> str:
    return decrypt_bytes(data, context).decode()


def lookup_hash(text: str) -> bytes:
    """Keyed hash used to find an encrypted value without decrypting every row."""
    return hmac.digest(derive_key("lookup"), text.encode(), hashlib.sha256)


class EncryptedText(TypeDecorator[str]):
    """A text column that is encrypted when written and decrypted when read."""

    impl = LargeBinary
    cache_ok = True

    def __init__(self, context: str) -> None:
        super().__init__()
        self.context = context

    def process_bind_param(self, value: str | None, dialect: Dialect) -> bytes | None:
        return None if value is None else encrypt(value, self.context)

    def process_result_value(self, value: Any | None, dialect: Dialect) -> str | None:
        return None if value is None else decrypt(bytes(value), self.context)
