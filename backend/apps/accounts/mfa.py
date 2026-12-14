"""TOTP enrolment and verification. Secrets are encrypted at rest."""
import secrets
from datetime import timedelta

import pyotp
from django.conf import settings
from django.contrib.auth.hashers import check_password, make_password
from django.utils import timezone

from apps.core.crypto import decrypt_text, encrypt_text

from .models import MFADevice, RecoveryCode, User


def _normalise_recovery_code(code: str) -> str:
    return code.replace("-", "").replace(" ", "").upper()


def generate_secret() -> str:
    return pyotp.random_base32()


def totp_for(secret: str) -> pyotp.TOTP:
    return pyotp.TOTP(secret, digits=6, interval=30)


def provisioning_uri(user: User, secret: str) -> str:
    return totp_for(secret).provisioning_uri(
        name=user.email, issuer_name=settings.MFA_ISSUER
    )


def verify_totp(secret: str, code: str) -> bool:
    code = (code or "").strip().replace(" ", "")
    if not code.isdigit() or len(code) != 6:
        return False
    return bool(totp_for(secret).verify(code, valid_window=1))


def create_device(user: User, secret: str) -> MFADevice:
    device, _ = MFADevice.objects.update_or_create(
        user=user,
        defaults={
            "secret_encrypted": encrypt_text(secret),
            "confirmed_at": None,
            "last_used_at": None,
        },
    )
    return device


def confirm_device(device: MFADevice) -> None:
    device.confirmed_at = timezone.now()
    device.last_used_at = timezone.now()
    device.save(update_fields=["confirmed_at", "last_used_at"])
    User.objects.filter(pk=device.user_id).update(mfa_enabled=True)


def read_secret(device: MFADevice) -> str:
    return decrypt_text(device.secret_encrypted)


def generate_recovery_codes(user: User) -> list[str]:
    count = settings.RECOVERY_CODE_COUNT
    raw_codes = [f"{secrets.token_hex(2)}-{secrets.token_hex(2)}".upper() for _ in range(count)]
    RecoveryCode.objects.filter(user=user).delete()
    RecoveryCode.objects.bulk_create(
        [
            RecoveryCode(user=user, code_hash=make_password(_normalise_recovery_code(code)))
            for code in raw_codes
        ]
    )
    return raw_codes


def verify_recovery_code(user: User, code: str) -> bool:
    normalised = _normalise_recovery_code(code)
    if len(normalised) != 8:
        return False
    for recovery in RecoveryCode.objects.filter(user=user, used_at__isnull=True):
        if check_password(normalised, recovery.code_hash):
            updated = RecoveryCode.objects.filter(
                pk=recovery.pk, used_at__isnull=True
            ).update(used_at=timezone.now())
            return updated == 1
    return False


def verify_second_factor(user: User, code: str) -> str | None:
    """Return the method used ('totp' or 'recovery') or None. TOTP first."""
    device = MFADevice.objects.filter(user=user, confirmed_at__isnull=False).first()
    if device:
        try:
            secret = read_secret(device)
        except ValueError:
            secret = ""
        if secret and verify_totp(secret, code):
            device.last_used_at = timezone.now()
            device.save(update_fields=["last_used_at"])
            return "totp"
    if verify_recovery_code(user, code):
        return "recovery"
    return None


def deactivate_mfa(user: User) -> None:
    MFADevice.objects.filter(user=user).delete()
    RecoveryCode.objects.filter(user=user).delete()
    User.objects.filter(pk=user.pk).update(mfa_enabled=False)


def mfa_lockout_ttl(user: User) -> int:
    """Kept for callers that display the lockout window."""
    return settings.MFA_FAILURE_WINDOW_SECONDS


def upcoming_window() -> tuple[int, int]:
    now = timezone.now()
    remaining = 30 - (now.second % 30)
    return remaining, int(timedelta(seconds=remaining).total_seconds())
