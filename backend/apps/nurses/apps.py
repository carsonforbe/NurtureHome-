from django.apps import AppConfig


class NursesConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "apps.nurses"
    verbose_name = "Nurse workforce"

    def ready(self):
        from . import signals  # noqa: F401
