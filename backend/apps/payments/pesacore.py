"""A small PesaCore client for M-Pesa collection.

Docs: https://pay.pesacore.co.ke/api (read 14 December 2026).

The key stays on the server. KES has no decimal places in the published API, the amount
range is 1 to 1,000,000, and the phone is a 254 number. A payment is confirmed only by a
signed webhook or a status check.
"""
import hashlib
import hmac
import json
import logging
import re
import urllib.error
import urllib.request
from decimal import Decimal

from django.conf import settings

logger = logging.getLogger("apps.payments")

KES_MIN = 1
KES_MAX = 1_000_000

# The published error table, turned into words a patient or clerk can act on.
ERROR_MESSAGES = {
    "unauthorized": "The payment provider rejected our key. Please pay the office directly.",
    "currency_unsupported": "The payment provider does not collect this currency.",
    "currency_not_enabled": "The payment provider has not switched on this currency.",
    "settlement_required": (
        "M-Pesa is not open yet: the provider has not approved the settlement details. "
        "Please pay the office directly."
    ),
    "amount_invalid": "The payment amount is outside the provider limit.",
    "duplicate_reference": "This payment is already open. Wait a minute, then try again.",
    "redirect_url_invalid": "The return address for this payment is not valid.",
    "rate_limited": "Too many payment attempts. Wait a minute, then try again.",
}


class PesacoreError(Exception):
    """The provider refused the request or could not be reached."""

    def __init__(self, message: str, code: str = "gateway_error"):
        super().__init__(message)
        self.code = code


def configured() -> bool:
    return bool(getattr(settings, "PESACORE_API_KEY", ""))


def normalise_phone(raw: str) -> str:
    """Turn 0722 000 111, +254722000111 or 00254722000111 into 254722000111.

    Return an empty string when the number is not a Kenyan mobile number, so the caller
    refuses the payment instead of asking the provider to prompt a wrong number.
    """
    digits = re.sub(r"\D", "", raw or "")
    if digits.startswith("00"):
        digits = digits[2:]
    if digits.startswith("0"):
        digits = "254" + digits[1:]
    if re.fullmatch(r"254[17]\d{8}", digits):
        return digits
    return ""


def _request(method: str, path: str, payload: dict | None = None, idempotency_key: str = "") -> dict:
    if not configured():
        raise PesacoreError("M-Pesa payment is not configured.", code="gateway_unconfigured")
    url = f"{settings.PESACORE_BASE_URL.rstrip('/')}{path}"
    body = json.dumps(payload).encode("utf-8") if payload is not None else None
    headers = {
        "Authorization": f"Bearer {settings.PESACORE_API_KEY}",
        "Content-Type": "application/json",
        "Accept": "application/json",
    }
    if idempotency_key:
        headers["Idempotency-Key"] = idempotency_key
    request = urllib.request.Request(url, data=body, method=method, headers=headers)
    try:
        with urllib.request.urlopen(request, timeout=settings.PESACORE_TIMEOUT_SECONDS) as response:
            raw = response.read() or b"{}"
    except urllib.error.HTTPError as exc:
        detail = "The payment provider refused this request."
        code = "gateway_rejected"
        try:
            parsed = json.loads(exc.read() or b"{}")
            code = str(parsed.get("error") or code)
            detail = ERROR_MESSAGES.get(code) or parsed.get("message") or detail
        except (ValueError, OSError):
            pass
        raise PesacoreError(detail, code=code) from exc
    except (urllib.error.URLError, TimeoutError, OSError) as exc:
        raise PesacoreError(
            "We could not reach the payment provider. Try again in a moment.",
            code="gateway_unreachable",
        ) from exc
    try:
        parsed = json.loads(raw)
    except ValueError as exc:
        raise PesacoreError("The payment provider sent an unreadable reply.") from exc
    if not isinstance(parsed, dict):
        raise PesacoreError("The payment provider sent an unreadable reply.")
    return parsed


def create_payment(
    *, amount_kes: Decimal, phone: str, reference: str, redirect_url: str
) -> dict:
    """Ask PesaCore to prompt the payer. Returns the payment record."""
    amount = Decimal(amount_kes)
    if amount != amount.to_integral_value():
        raise PesacoreError(
            "M-Pesa payments must be whole shillings.", code="amount_invalid"
        )
    shillings = int(amount)
    if not KES_MIN <= shillings <= KES_MAX:
        raise PesacoreError(
            f"M-Pesa payments must be between KES {KES_MIN:,} and KES {KES_MAX:,}.",
            code="amount_invalid",
        )
    number = normalise_phone(phone)
    if not number:
        raise PesacoreError(
            "Enter a Kenyan M-Pesa number, for example 0722 000 111.", code="phone_invalid"
        )
    body = {
        "amount": shillings,
        "currency": "KES",
        "reference": reference,
        "phone": number,
    }
    # PesaCore only accepts an HTTPS return address. Leave it out rather than let a local
    # or staging http URL make the whole prompt fail.
    if redirect_url.startswith("https://"):
        body["redirect_url"] = redirect_url
    data = _request(
        "POST", "/api/v1/payments", body, idempotency_key=f"nhc-{reference}"
    )
    if not data.get("id"):
        raise PesacoreError(
            data.get("message") or "The payment provider did not start a prompt."
        )
    return data


def payment_status(payment_id: str) -> dict:
    """Read the truth about one payment from the provider."""
    data = _request("GET", f"/api/v1/payments/{payment_id}")
    if not data.get("id"):
        raise PesacoreError("The payment provider returned no payment.")
    return data


def verify_signature(raw_body: bytes, signature: str) -> bool:
    """PesaCore signs the raw webhook body with HMAC-SHA256 and the webhook secret."""
    secret = getattr(settings, "PESACORE_WEBHOOK_SECRET", "")
    value = (signature or "").strip()
    if value.lower().startswith("sha256="):
        value = value.split("=", 1)[1].strip()
    if not secret or not value:
        return False
    expected = hmac.new(secret.encode("utf-8"), raw_body, hashlib.sha256).hexdigest()
    return hmac.compare_digest(expected, value.lower())
