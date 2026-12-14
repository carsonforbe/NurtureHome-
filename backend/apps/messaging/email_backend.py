"""Django email backend for Resend.

Use it when there is no SMTP server:
``EMAIL_BACKEND=apps.messaging.email_backend.ResendEmailBackend`` and ``RESEND_API_KEY``.
The HTML alternative is sent as the ``html`` field, the plain text as ``text``. The provider
message id is kept on the message, so a test send can be looked up in the Resend dashboard.
"""
import json
import urllib.error
import urllib.request

from django.conf import settings
from django.core.mail.backends.base import BaseEmailBackend


class ResendEmailBackend(BaseEmailBackend):
    def send_messages(self, email_messages) -> int:
        if not email_messages:
            return 0
        key = getattr(settings, "RESEND_API_KEY", "")
        if not key:
            raise RuntimeError("RESEND_API_KEY is not set.")
        sent = 0
        for message in email_messages:
            body = {
                "from": message.from_email or settings.DEFAULT_FROM_EMAIL,
                "to": list(message.to),
                "subject": message.subject,
                "text": message.body,
            }
            for content, mimetype in getattr(message, "alternatives", []):
                if mimetype == "text/html":
                    body["html"] = content
            request = urllib.request.Request(
                settings.RESEND_API_URL,
                data=json.dumps(body).encode("utf-8"),
                method="POST",
                headers={
                    "Authorization": f"Bearer {key}",
                    "Content-Type": "application/json",
                },
            )
            try:
                with urllib.request.urlopen(
                    request, timeout=settings.EMAIL_TIMEOUT_SECONDS
                ) as response:
                    raw = response.read()
            except urllib.error.HTTPError as exc:
                detail = exc.read().decode("utf-8", "replace")[:300]
                raise RuntimeError(f"Mail provider refused the message ({exc.code}): {detail}")
            except (urllib.error.URLError, TimeoutError, OSError) as exc:
                raise RuntimeError(f"Mail provider unreachable: {exc}")
            try:
                message.provider_message_id = str(json.loads(raw or b"{}").get("id") or "")
            except ValueError:
                message.provider_message_id = ""
            sent += 1
        return sent
