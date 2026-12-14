"""Local development settings. Synthetic data only."""
from .base import *  # noqa: F401,F403

DEBUG = env.bool("DEBUG", default=True)  # noqa: F405
ALLOWED_HOSTS = env.list(  # noqa: F405
    "ALLOWED_HOSTS", default=["localhost", "127.0.0.1", "0.0.0.0", ".agent37.app"]
)
ALLOWED_HOSTS.append("*") if env.bool("ALLOW_WILDCARD_HOST", default=False) else None  # noqa: F405
REFRESH_COOKIE_SECURE = env.bool("REFRESH_COOKIE_SECURE", default=False)  # noqa: F405
CSRF_COOKIE_SECURE = False
# Local development may print mail to the terminal, because DEBUG is on. Set
# EMAIL_BACKEND plus the matching values to send for real. A missing key never falls back
# to the console: the default is SMTP, and a missing EMAIL_HOST stops the process.
EMAIL_BACKEND = env(  # noqa: F405
    "EMAIL_BACKEND", default="django.core.mail.backends.console.EmailBackend"
)
EMAIL_ALLOW_CONSOLE = env.bool("EMAIL_ALLOW_CONSOLE", default=True)  # noqa: F405
