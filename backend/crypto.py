"""Encryption at rest for secrets stored in the database (currently the user's YouTube API key)."""
import base64
import hashlib
import logging
from typing import Optional

from cryptography.fernet import Fernet, InvalidToken
from sqlalchemy.types import String, TypeDecorator

from backend import config

logger = logging.getLogger(__name__)

PREFIX = "enc:v1:"


def _fernet() -> Fernet:
    # Derive a dedicated key from the app secret so the raw JWT signing secret is never used directly.
    digest = hashlib.sha256(b"yt-analyzer/fernet/v1:" + config.SECRET_KEY.encode()).digest()
    return Fernet(base64.urlsafe_b64encode(digest))


def is_encrypted(value: Optional[str]) -> bool:
    return bool(value) and value.startswith(PREFIX)


def encrypt(value: str) -> str:
    return PREFIX + _fernet().encrypt(value.encode()).decode()


def decrypt(value: Optional[str]) -> Optional[str]:
    """Decrypt a stored value. Legacy plaintext values (no prefix) are returned unchanged."""
    if value is None or not value.startswith(PREFIX):
        return value
    try:
        return _fernet().decrypt(value[len(PREFIX):].encode()).decode()
    except InvalidToken:
        logger.error("Could not decrypt a stored secret (was the app secret_key changed?)")
        return None


def mask(value: Optional[str]) -> Optional[str]:
    if not value:
        return None
    return "*" * 8 + value[-4:]


class EncryptedString(TypeDecorator):
    """String column that is transparently encrypted on write and decrypted on read."""
    impl = String
    cache_ok = True

    def process_bind_param(self, value, dialect):
        if value is None or is_encrypted(value):
            return value
        return encrypt(value)

    def process_result_value(self, value, dialect):
        return decrypt(value)
