"""Mail route checks: a missing key must stop the process and the test send."""
import io

import pytest
from django.core.exceptions import ImproperlyConfigured
from django.core.management import CommandError, call_command

from apps.messaging import health

CONSOLE = "django.core.mail.backends.console.EmailBackend"
SMTP = "django.core.mail.backends.smtp.EmailBackend"
RESEND = "apps.messaging.email_backend.ResendEmailBackend"
LOCMEM = "django.core.mail.backends.locmem.EmailBackend"


def test_console_backend_fails_outside_debug(settings):
    settings.EMAIL_BACKEND = CONSOLE
    settings.DEBUG = False
    settings.EMAIL_ALLOW_CONSOLE = False
    problems = health.missing_settings()
    assert any("console backend" in problem for problem in problems)
    with pytest.raises(ImproperlyConfigured, match="EMAIL_ALLOW_CONSOLE"):
        health.validate_email_configuration()


def test_console_backend_can_be_chosen_for_development(settings):
    settings.EMAIL_BACKEND = CONSOLE
    settings.DEBUG = False
    settings.EMAIL_ALLOW_CONSOLE = True
    assert health.missing_settings() == []
    health.validate_email_configuration()


def test_smtp_needs_a_host(settings):
    settings.EMAIL_BACKEND = SMTP
    settings.DEBUG = False
    settings.EMAIL_HOST = ""
    with pytest.raises(ImproperlyConfigured, match="EMAIL_HOST"):
        health.validate_email_configuration()


def test_resend_needs_a_key(settings):
    settings.EMAIL_BACKEND = RESEND
    settings.DEBUG = False
    settings.RESEND_API_KEY = ""
    with pytest.raises(ImproperlyConfigured, match="RESEND_API_KEY"):
        health.validate_email_configuration()


def test_resend_with_a_key_passes(settings):
    settings.EMAIL_BACKEND = RESEND
    settings.RESEND_API_KEY = "re_synthetic_key"
    settings.DEFAULT_FROM_EMAIL = "Nurture Homecare <no-reply@nurturehomecare.co.ke>"
    health.validate_email_configuration()


def test_test_backends_are_always_allowed(settings):
    settings.EMAIL_BACKEND = LOCMEM
    settings.DEBUG = False
    health.validate_email_configuration()


def test_unknown_backend_is_refused(settings):
    settings.EMAIL_BACKEND = "example.MissingBackend"
    with pytest.raises(ImproperlyConfigured, match="unknown backend"):
        health.validate_email_configuration()


def test_test_send_refuses_the_console(settings):
    settings.EMAIL_BACKEND = CONSOLE
    settings.DEBUG = True
    with pytest.raises(CommandError, match="console backend"):
        call_command("send_test_email", "carsonforbe@gmail.com", stdout=io.StringIO())


def test_test_send_names_the_missing_variable(settings):
    settings.EMAIL_BACKEND = SMTP
    settings.DEBUG = False
    settings.EMAIL_HOST = ""
    with pytest.raises(CommandError, match="EMAIL_HOST"):
        call_command("send_test_email", "carsonforbe@gmail.com", stdout=io.StringIO())


def test_test_send_hands_the_message_to_the_backend(settings, mailoutbox):
    settings.EMAIL_BACKEND = LOCMEM
    out = io.StringIO()
    call_command("send_test_email", "carsonforbe@gmail.com", stdout=out)
    assert len(mailoutbox) == 1
    message = mailoutbox[0]
    assert message.to == ["carsonforbe@gmail.com"]
    assert any(mimetype == "text/html" for _content, mimetype in message.alternatives)
    assert "KES" not in message.body
    assert "not proof of delivery" in out.getvalue()
