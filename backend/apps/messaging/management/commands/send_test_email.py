"""Send one rendered booking email, so a real inbox can check the design and delivery.

The command refuses the console backend by default. A printed message is not proof of
delivery, so the only accepted outcomes are a provider id or a successful SMTP handover.
"""
from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.core.mail import EmailMultiAlternatives

from apps.messaging.email import render_email_html
from apps.messaging.health import (
    CONSOLE_BACKEND,
    RESEND_BACKEND,
    SMTP_BACKEND,
    email_backend,
    missing_settings,
)

SMTP_VARS = (
    "EMAIL_BACKEND=django.core.mail.backends.smtp.EmailBackend\n"
    "EMAIL_HOST=smtp.your-provider.example\n"
    "EMAIL_PORT=587\n"
    "EMAIL_HOST_USER=your-smtp-user\n"
    "EMAIL_HOST_PASSWORD=your-smtp-password\n"
    "EMAIL_USE_TLS=true\n"
    "DEFAULT_FROM_EMAIL=Nurture Homecare <no-reply@your-domain>"
)
RESEND_VARS = (
    "EMAIL_BACKEND=apps.messaging.email_backend.ResendEmailBackend\n"
    "RESEND_API_KEY=re_your_key\n"
    "DEFAULT_FROM_EMAIL=Nurture Homecare <no-reply@your-domain>"
)


class Command(BaseCommand):
    help = "Send a sample visit-confirmation email to one address."

    def add_arguments(self, parser):
        parser.add_argument("address")
        parser.add_argument("--name", default="Carson", help="Name used in the greeting.")
        parser.add_argument(
            "--allow-console",
            action="store_true",
            help="Print the message to the terminal instead of sending it. Not proof of delivery.",
        )

    def handle(self, *args, **options):
        backend = email_backend()
        if backend == CONSOLE_BACKEND and not options["allow_console"]:
            raise CommandError(
                "Mail is set to the console backend, so nothing would be delivered.\n"
                "Set one of these routes:\n\n"
                f"{RESEND_VARS}\n\nor\n\n{SMTP_VARS}\n\n"
                "Then run this command again."
            )
        problems = missing_settings()
        if problems:
            raise CommandError(
                "Mail is not configured. " + " ".join(problems) + "\n\n"
                f"Set one of these routes:\n\n{RESEND_VARS}\n\nor\n\n{SMTP_VARS}"
            )

        subject = "Visit NHC-261214-DEMO01 is confirmed for Mon 21 Dec 2026"
        body = (
            f"Hello {options['name']},\n\n"
            "Your visit NHC-261214-DEMO01 is confirmed.\n\n"
            "Service: Home nursing visit\n"
            "Nurse: Amani Otieno\n"
            "When: Mon 21 Dec 2026, Morning (8am – 12pm)\n"
            "Where: 12 Riverside Drive, Westlands\n\n"
            "The nurse will call the number on the booking before arrival. If you need to move "
            "the visit, do it in your account or call +254 700 000 000.\n\n"
            "Nurture Homecare Services\n"
            "Please do not reply to this email."
        )
        message = EmailMultiAlternatives(
            subject, body, settings.DEFAULT_FROM_EMAIL, [options["address"]]
        )
        message.attach_alternative(render_email_html(subject=subject, body=body), "text/html")
        try:
            sent = message.send(fail_silently=False)
        except Exception as exc:
            raise CommandError(f"The mail provider did not accept the message: {exc}") from exc
        if not sent:
            raise CommandError("The mail backend accepted no message.")

        provider_id = getattr(message, "provider_message_id", "")
        if backend == RESEND_BACKEND:
            self.stdout.write(
                self.style.SUCCESS(
                    f"Resend accepted 1 message for {options['address']}. "
                    f"Provider id: {provider_id or '(none returned)'}. "
                    "Find it in the Resend dashboard to confirm delivery."
                )
            )
        elif backend == SMTP_BACKEND:
            self.stdout.write(
                self.style.SUCCESS(
                    f"{settings.EMAIL_HOST} accepted 1 message for {options['address']} "
                    "from the SMTP route. Check that inbox to confirm arrival."
                )
            )
        else:
            self.stdout.write(
                self.style.WARNING(
                    f"{sent} message(s) printed by {backend}; this is not proof of delivery."
                )
            )
