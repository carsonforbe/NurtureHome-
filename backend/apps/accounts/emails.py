from django.conf import settings
from django.core.mail import EmailMultiAlternatives

from apps.messaging.email import render_email_html


def _send(*, email: str, full_name: str, subject: str, body: str, action_url: str, label: str) -> None:
    message = EmailMultiAlternatives(
        subject,
        f"Hello {full_name},\n\n{body}\n\n{action_url}\n\nNurture Homecare",
        settings.DEFAULT_FROM_EMAIL,
        [email],
    )
    message.attach_alternative(
        render_email_html(
            subject=subject,
            body=f"Hello {full_name},\n\n{body}",
            action_url=action_url,
            action_label=label,
            footer_note="If you did not ask for this, ignore this email.",
        ),
        "text/html",
    )
    message.send(fail_silently=False)


def send_email_verification_email(email: str, full_name: str, token: str) -> None:
    verify_url = f"{settings.FRONTEND_URL.rstrip('/')}/verify-email?token={token}"
    _send(
        email=email,
        full_name=full_name,
        subject="Confirm your email for Nurture Homecare",
        body=(
            "Please confirm this email address for your Nurture Homecare account. "
            "The link works once and expires in 24 hours."
        ),
        action_url=verify_url,
        label="Confirm my email",
    )


def send_password_reset_email(email: str, full_name: str, token: str) -> None:
    reset_url = f"{settings.FRONTEND_URL.rstrip('/')}/reset-password?token={token}"
    _send(
        email=email,
        full_name=full_name,
        subject="Reset your Nurture Homecare password",
        body=(
            "We received a request to reset the password for your Nurture Homecare account. "
            "The link works once and expires in one hour. If you did not ask for this, ignore "
            "this email. Your password stays the same."
        ),
        action_url=reset_url,
        label="Choose a new password",
    )
