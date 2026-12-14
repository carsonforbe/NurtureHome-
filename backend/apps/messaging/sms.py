"""SMS gateway client.

The project does not ship provider credentials. When ``SMS_GATEWAY_URL`` and ``SMS_API_KEY``
are set, an approved provider is called with a small JSON body. When they are not set the
message is stored as skipped, never pretended to be sent. This mirrors the payment approach.
"""
import json
import urllib.error
import urllib.request

from django.conf import settings


class SmsNotConfigured(Exception):
    """No gateway credentials, so no delivery was attempted."""


class SmsTemporaryError(Exception):
    """The provider may accept the message later. Safe to retry."""


class SmsPermanentError(Exception):
    """The provider refused the message. Retrying will not help."""


def sms_configured() -> bool:
    """True when a gateway URL and key are set, so a text can really leave the platform."""
    return bool((settings.SMS_GATEWAY_URL or "").strip() and (settings.SMS_API_KEY or "").strip())


def send_sms(*, to: str, message: str) -> str:
    """Send one SMS and return the provider reference. Raises on any problem."""
    url = (settings.SMS_GATEWAY_URL or "").strip()
    api_key = (settings.SMS_API_KEY or "").strip()
    if not url or not api_key:
        raise SmsNotConfigured("SMS gateway is not configured.")
    body = {
        "to": to,
        "message": message,
        "sender_id": settings.SMS_SENDER_ID,
    }
    request = urllib.request.Request(
        url,
        data=json.dumps(body).encode("utf-8"),
        headers={
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
            "Accept": "application/json",
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=settings.SMS_TIMEOUT_SECONDS) as response:
            raw = response.read().decode("utf-8") or "{}"
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", "replace")[:300]
        if 400 <= exc.code < 500 and exc.code not in (408, 429):
            raise SmsPermanentError(f"SMS gateway refused the message ({exc.code}): {detail}")
        raise SmsTemporaryError(f"SMS gateway error {exc.code}: {detail}")
    except (urllib.error.URLError, TimeoutError, OSError) as exc:
        raise SmsTemporaryError(f"SMS gateway unreachable: {exc}")
    try:
        payload = json.loads(raw)
    except json.JSONDecodeError:
        return ""
    if isinstance(payload, dict):
        for key in ("id", "message_id", "reference", "messageId"):
            if payload.get(key):
                return str(payload[key])[:120]
        data = payload.get("data")
        if isinstance(data, dict):
            for key in ("id", "message_id", "reference"):
                if data.get(key):
                    return str(data[key])[:120]
    return ""
