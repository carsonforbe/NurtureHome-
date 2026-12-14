"""Automated test settings. Uses PostgreSQL; never uses real patient data."""
import os
from pathlib import Path

from .base import *  # noqa: F401,F403

DEBUG = False
SECRET_KEY = "test-secret-key-not-for-deployment"
ALLOWED_HOSTS = ["testserver", "localhost", "127.0.0.1"]
PASSWORD_HASHERS = ["django.contrib.auth.hashers.MD5PasswordHasher"]
EMAIL_BACKEND = "django.core.mail.backends.locmem.EmailBackend"
CELERY_TASK_ALWAYS_EAGER = True
REFRESH_COOKIE_SECURE = False
CSRF_COOKIE_SECURE = False

# Prefer an explicit DATABASE_URL. Otherwise use the local development PostgreSQL
# cluster if it exists, so the suite runs against real PostgreSQL, not SQLite.
if not os.environ.get("DATABASE_URL"):
    pgdata = Path(BASE_DIR) / ".pgdata"  # noqa: F405
    if pgdata.exists():
        DATABASES = {
            "default": {
                "ENGINE": "django.db.backends.postgresql",
                "NAME": "mobile_nurse",
                "USER": "postgres",
                "PASSWORD": "",
                "HOST": "127.0.0.1",
                "PORT": "5432",
                "TEST": {"NAME": "test_mobile_nurse"},
            }
        }
    else:
        DATABASES = {
            "default": {
                "ENGINE": "django.db.backends.postgresql",
                "NAME": "mobile_nurse",
                "USER": "postgres",
                "PASSWORD": "postgres",
                "HOST": "localhost",
                "PORT": "5432",
                "TEST": {"NAME": "test_mobile_nurse"},
            }
        }

LOGGING["root"]["level"] = "CRITICAL"  # noqa: F405
