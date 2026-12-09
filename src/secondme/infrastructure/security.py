"""Secrets: password hashing, session JWTs, access-token hashing, API-key encryption.

All keyed by settings.secret_key (SECRET_KEY env on a server, a generated file locally).
"""

from __future__ import annotations

import hashlib
import secrets
from functools import lru_cache

from corewishlib.auth import JWTManager, PasswordHasher
from corewishlib.crypto import AESGCMCipher

from secondme.infrastructure.config.settings import settings

TOKEN_PREFIX = "smt_"


@lru_cache(maxsize=1)
def _cipher() -> AESGCMCipher:
    return AESGCMCipher(settings.secret_key)


@lru_cache(maxsize=1)
def jwt_manager() -> JWTManager:
    return JWTManager(settings.secret_key, issuer="secondme",
                      access_token_expire_minutes=settings.SESSION_DAYS * 24 * 60)


password_hasher = PasswordHasher()


def encrypt_secret(plaintext: str, context: str) -> str:
    """AES-GCM, bound to *context* (e.g. the provider id) so ciphertexts can't be swapped."""
    return _cipher().encrypt(plaintext, associated_data=context) if plaintext else ""


def decrypt_secret(token: str, context: str) -> str:
    return _cipher().decrypt(token, associated_data=context) if token else ""


def new_access_token() -> tuple[str, str, str]:
    """(plaintext, sha256 hash, display prefix) for a personal access token."""
    plaintext = TOKEN_PREFIX + secrets.token_urlsafe(32)
    return plaintext, hash_token(plaintext), plaintext[:10]


def hash_token(plaintext: str) -> str:
    return hashlib.sha256(plaintext.encode("utf-8")).hexdigest()
