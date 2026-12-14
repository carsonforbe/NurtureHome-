from django.apps import AppConfig


class MessagingConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "apps.messaging"
    verbose_name = "Email and SMS messaging"

    def ready(self):
        # Fail at startup when mail has no route, so no process runs with console mail in
        # production. Test settings use the in-memory backend and pass this check.
        from .health import validate_email_configuration

        validate_email_configuration()
