"""Symmetric encryption for sensitive at-rest values such as TOTP secrets."""
import base64
import hashlib

from cryptography.fernet import Fernet, InvalidToken
from django.conf import settings
from django.core.exceptions import ImproperlyConfigured


def _fernet() -> Fernet:
    key = settings.MFA_ENCRYPTION_KEY
    if key:
        try:
            return Fernet(key.encode())
        except (ValueError, TypeError) as exc:
            raise ImproperlyConfigured("MFA_ENCRYPTION_KEY is not a valid Fernet key.") from exc
    if not settings.DEBUG and settings.ENVIRONMENT != "test":
        raise ImproperlyConfigured(
            "MFA_ENCRYPTION_KEY must be set outside development and tests."
        )
    digest = hashlib.sha256(settings.SECRET_KEY.encode()).digest()
    return Fernet(base64.urlsafe_b64encode(digest))


def encrypt_text(value: str) -> str:
    return _fernet().encrypt(value.encode()).decode()


def decrypt_text(value: str) -> str:
    try:
        return _fernet().decrypt(value.encode()).decode()
    except InvalidToken as exc:
        raise ValueError("Stored secret cannot be decrypted with this key.") from exc
