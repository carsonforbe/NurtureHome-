"""Mail configuration checks.

A real mail route must be chosen in every environment that sends to people. The console
backend is only allowed during local development, and only when it is asked for, so a
missing key can never pass for "sent" in production.
"""
from django.conf import settings
from django.core.exceptions import ImproperlyConfigured

CONSOLE_BACKEND = "django.core.mail.backends.console.EmailBackend"
SMTP_BACKEND = "django.core.mail.backends.smtp.EmailBackend"
RESEND_BACKEND = "apps.messaging.email_backend.ResendEmailBackend"
TEST_BACKENDS = {
    "django.core.mail.backends.locmem.EmailBackend",
    "django.core.mail.backends.dummy.EmailBackend",
}


def email_backend() -> str:
    return getattr(settings, "EMAIL_BACKEND", "") or ""


def is_test_backend() -> bool:
    return email_backend() in TEST_BACKENDS


def missing_settings() -> list[str]:
    """Return the environment variables that must be set for the chosen backend."""
    backend = email_backend()
    problems: list[str] = []
    if backend in TEST_BACKENDS:
        return problems
    if backend == CONSOLE_BACKEND:
        if not settings.DEBUG and not getattr(settings, "EMAIL_ALLOW_CONSOLE", False):
            problems.append(
                "EMAIL_BACKEND is the console backend, which prints mail instead of sending "
                "it. Set a real backend, or set EMAIL_ALLOW_CONSOLE=true on a development box."
            )
        return problems
    if backend == SMTP_BACKEND:
        if not getattr(settings, "EMAIL_HOST", ""):
            problems.append("EMAIL_HOST is empty.")
    elif backend == RESEND_BACKEND:
        if not getattr(settings, "RESEND_API_KEY", ""):
            problems.append("RESEND_API_KEY is empty.")
    else:
        problems.append(f"EMAIL_BACKEND points at an unknown backend: {backend or '(empty)'}.")
    if not getattr(settings, "DEFAULT_FROM_EMAIL", ""):
        problems.append("DEFAULT_FROM_EMAIL is empty.")
    return problems


def validate_email_configuration() -> None:
    """Raise at process start, not at the first booking, when mail cannot be sent."""
    problems = missing_settings()
    if problems:
        raise ImproperlyConfigured(
            "Mail is not configured. " + " ".join(problems) + " See docs/DEPLOYMENT.md."
        )
