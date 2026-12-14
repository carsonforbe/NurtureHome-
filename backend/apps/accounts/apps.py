from django.apps import AppConfig


class AccountsConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "apps.accounts"
    verbose_name = "Accounts and access"

    def ready(self):
        # Register the OpenAPI security scheme for the custom JWT class.
        from . import schema  # noqa: F401
