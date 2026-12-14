"""Email ownership verification.

The link carries a signed token with a random nonce. Only a hash of the token is stored, so a
database leak cannot produce a working link. A token works once and expires.
"""
import hashlib
import logging
import secrets
from datetime import timedelta

from django.conf import settings
from django.core import signing
from django.db import transaction
from django.utils import timezone

from .emails import send_email_verification_email
from .models import EmailVerificationToken, User

logger = logging.getLogger("apps.accounts")

SALT = "mobile-nurse-email-verify"


def issue_verification(user: User) -> str:
    """Create a fresh token for the account and email it. Returns the raw token."""
    raw_token = signing.dumps(
        {"uid": str(user.pk), "nonce": secrets.token_hex(8)},
        salt=SALT,
    )
    with transaction.atomic():
        EmailVerificationToken.objects.filter(user=user, used_at__isnull=True).delete()
        EmailVerificationToken.objects.create(
            user=user,
            token_hash=hashlib.sha256(raw_token.encode()).hexdigest(),
            expires_at=timezone.now()
            + timedelta(seconds=settings.EMAIL_VERIFICATION_TIMEOUT_SECONDS),
        )
    try:
        send_email_verification_email(user.email, user.full_name, raw_token)
    except Exception:  # pragma: no cover - a mail outage must not break registration
        logger.exception("Email verification message failed for user %s", user.pk)
    return raw_token


def verify_email(raw_token: str) -> User | None:
    """Consume a valid token and mark the account verified. Returns None when invalid."""
    try:
        data = signing.loads(
            raw_token,
            salt=SALT,
            max_age=settings.EMAIL_VERIFICATION_TIMEOUT_SECONDS,
        )
    except signing.BadSignature:
        return None

    user = User.objects.filter(pk=data.get("uid"), is_active=True).first()
    if user is None:
        return None

    token_hash = hashlib.sha256(raw_token.encode()).hexdigest()
    with transaction.atomic():
        record = (
            EmailVerificationToken.objects.select_for_update()
            .filter(
                user=user,
                token_hash=token_hash,
                used_at__isnull=True,
                expires_at__gt=timezone.now(),
            )
            .first()
        )
        if record is None:
            return None
        record.used_at = timezone.now()
        record.save(update_fields=["used_at"])
        if not user.email_verified:
            user.email_verified_at = timezone.now()
            user.save(update_fields=["email_verified_at", "updated_at"])
    return user
