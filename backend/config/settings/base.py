"""Shared settings for Nurture Home Care. Environment specific modules extend this."""
import os
from datetime import timedelta
from pathlib import Path

import environ

BASE_DIR = Path(__file__).resolve().parent.parent.parent

env = environ.Env()
environ.Env.read_env(os.path.join(BASE_DIR, ".env"))

SECRET_KEY = env("DJANGO_SECRET_KEY", default="dev-only-insecure-key-change-me")
DEBUG = env.bool("DEBUG", default=False)
ALLOWED_HOSTS = env.list("ALLOWED_HOSTS", default=["localhost", "127.0.0.1"])
FRONTEND_URL = env("FRONTEND_URL", default="http://localhost:5173")
CORS_ALLOWED_ORIGINS = env.list("CORS_ALLOWED_ORIGINS", default=[FRONTEND_URL])
CSRF_TRUSTED_ORIGINS = env.list("CSRF_TRUSTED_ORIGINS", default=[FRONTEND_URL])
ENVIRONMENT = env("ENVIRONMENT", default="development")

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "corsheaders",
    "rest_framework",
    "rest_framework_simplejwt.token_blacklist",
    "drf_spectacular",
    "apps.core",
    "apps.audit",
    "apps.accounts",
    "apps.catalogue",
    "apps.patients",
    "apps.bookings",
    "apps.nurses",
    "apps.visits",
    "apps.operations",
    "apps.payments",
    "apps.notifications",
    "apps.messaging",
    "apps.privacy",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "corsheaders.middleware.CorsMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
    "apps.core.middleware.RequestContextMiddleware",
    "apps.audit.middleware.AuditContextMiddleware",
]

ROOT_URLCONF = "config.urls"
WSGI_APPLICATION = "config.wsgi.application"
ASGI_APPLICATION = "config.asgi.application"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [BASE_DIR / "templates"],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.debug",
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
            ],
        },
    },
]

DATABASES = {
    "default": env.db(
        "DATABASE_URL",
        default="postgresql://postgres:postgres@localhost:5432/mobile_nurse",
    )
}
DATABASES["default"]["ATOMIC_REQUESTS"] = False
DATABASES["default"]["CONN_MAX_AGE"] = env.int("DB_CONN_MAX_AGE", default=60)

REDIS_URL = env("REDIS_URL", default="")
if REDIS_URL:
    CACHES = {
        "default": {
            "BACKEND": "django.core.cache.backends.redis.RedisCache",
            "LOCATION": REDIS_URL,
            "KEY_PREFIX": "mn",
        }
    }
else:
    CACHES = {
        "default": {
            "BACKEND": "django.core.cache.backends.locmem.LocMemCache",
            "LOCATION": "mobile-nurse-local",
        }
    }

CELERY_BROKER_URL = env("CELERY_BROKER_URL", default=REDIS_URL)
CELERY_RESULT_BACKEND = env("CELERY_RESULT_BACKEND", default=REDIS_URL)
CELERY_TASK_ALWAYS_EAGER = env.bool("CELERY_TASK_ALWAYS_EAGER", default=not bool(REDIS_URL))
CELERY_TASK_TIME_LIMIT = 300
CELERY_TASK_SOFT_TIME_LIMIT = 240

AUTH_USER_MODEL = "accounts.User"

AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {
        "NAME": "django.contrib.auth.password_validation.MinimumLengthValidator",
        "OPTIONS": {"min_length": 10},
    },
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]

PASSWORD_HASHERS = [
    "django.contrib.auth.hashers.Argon2PasswordHasher",
    "django.contrib.auth.hashers.PBKDF2PasswordHasher",
    "django.contrib.auth.hashers.PBKDF2SHA1PasswordHasher",
    "django.contrib.auth.hashers.ScryptPasswordHasher",
]

LANGUAGE_CODE = "en-gb"
TIME_ZONE = "Africa/Nairobi"
USE_I18N = True
USE_TZ = True

STATIC_URL = "/static/"
STATIC_ROOT = BASE_DIR / "staticfiles"
MEDIA_URL = "/media/"
MEDIA_ROOT = Path(env("MEDIA_ROOT", default=str(BASE_DIR / "media")))
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

REST_FRAMEWORK = {
    "DEFAULT_AUTHENTICATION_CLASSES": [
        "apps.accounts.authentication.VersionedJWTAuthentication",
    ],
    "DEFAULT_PERMISSION_CLASSES": ["rest_framework.permissions.IsAuthenticated"],
    "DEFAULT_SCHEMA_CLASS": "drf_spectacular.openapi.AutoSchema",
    "DEFAULT_PAGINATION_CLASS": "apps.core.pagination.StandardPagination",
    "PAGE_SIZE": 20,
    "DEFAULT_THROTTLE_CLASSES": [
        "rest_framework.throttling.AnonRateThrottle",
        "rest_framework.throttling.UserRateThrottle",
    ],
    "DEFAULT_THROTTLE_RATES": {
        "anon": env("THROTTLE_ANON", default="60/min"),
        "user": env("THROTTLE_USER", default="240/min"),
        "auth_login": env("THROTTLE_AUTH_LOGIN", default="10/min"),
        "auth_register": env("THROTTLE_AUTH_REGISTER", default="5/hour"),
        "auth_mfa": env("THROTTLE_AUTH_MFA", default="10/min"),
        "auth_password_reset": env("THROTTLE_PASSWORD_RESET", default="5/hour"),
        "auth_email": env("THROTTLE_AUTH_EMAIL", default="5/hour"),
    },
    "EXCEPTION_HANDLER": "apps.core.exceptions.api_exception_handler",
}

SIMPLE_JWT = {
    "ACCESS_TOKEN_LIFETIME": timedelta(minutes=env.int("ACCESS_TOKEN_MINUTES", default=15)),
    "REFRESH_TOKEN_LIFETIME": timedelta(days=env.int("REFRESH_TOKEN_DAYS", default=7)),
    "ROTATE_REFRESH_TOKENS": False,
    "BLACKLIST_AFTER_ROTATION": False,
    "ALGORITHM": "HS256",
    "SIGNING_KEY": env("JWT_SIGNING_KEY", default=SECRET_KEY),
    "AUTH_HEADER_TYPES": ("Bearer",),
    "USER_ID_FIELD": "id",
    "USER_ID_CLAIM": "user_id",
    "TOKEN_TYPE_CLAIM": "token_type",
    "UPDATE_LAST_LOGIN": False,
}

REFRESH_COOKIE_NAME = "mn_refresh"
REFRESH_COOKIE_PATH = "/api/v1/auth/"
REFRESH_COOKIE_SECURE = env.bool("REFRESH_COOKIE_SECURE", default=not DEBUG)
COOKIE_SAMESITE = env("COOKIE_SAMESITE", default="Strict")
MFA_TOKEN_LIFETIME_MINUTES = env.int("MFA_TOKEN_LIFETIME_MINUTES", default=10)
MFA_ISSUER = env("MFA_ISSUER", default="Nurture Homecare")
MFA_ENCRYPTION_KEY = env("MFA_ENCRYPTION_KEY", default="")
MFA_MAX_FAILED_ATTEMPTS = env.int("MFA_MAX_FAILED_ATTEMPTS", default=5)
MFA_FAILURE_WINDOW_SECONDS = env.int("MFA_FAILURE_WINDOW_SECONDS", default=900)
LOGIN_MAX_FAILED_ATTEMPTS = env.int("LOGIN_MAX_FAILED_ATTEMPTS", default=5)
LOGIN_LOCKOUT_SECONDS = env.int("LOGIN_LOCKOUT_SECONDS", default=900)
RECOVERY_CODE_COUNT = 8

# Booking rules. Nurse-level availability is introduced in Milestone 3.
BOOKING_WINDOW_CAPACITY = env.int("BOOKING_WINDOW_CAPACITY", default=2)
BOOKING_HORIZON_DAYS = env.int("BOOKING_HORIZON_DAYS", default=14)
BOOKING_LEAD_HOURS = env.int("BOOKING_LEAD_HOURS", default=4)
BOOKING_CONSENT_VERSION = env("BOOKING_CONSENT_VERSION", default="2026-12")
# Pins are optional. When a pin is given it must fall inside the area radius, if one is set.

# M-Pesa through PesaCore. The key and webhook secret stay on the server. KES settles to
# the till or bank account registered in the PesaCore dashboard. Leave the key empty to keep
# online payment switched off: the API answers 503 and never fakes a payment.
PESACORE_API_KEY = env("PESACORE_API_KEY", default="")
PESACORE_WEBHOOK_SECRET = env("PESACORE_WEBHOOK_SECRET", default="")
PESACORE_BASE_URL = env("PESACORE_BASE_URL", default="https://pay.pesacore.co.ke")
PESACORE_REDIRECT_URL = env("PESACORE_REDIRECT_URL", default="")
PESACORE_TIMEOUT_SECONDS = env.int("PESACORE_TIMEOUT_SECONDS", default=20)

# Mail has no console fallback outside development. With SMTP chosen and no EMAIL_HOST, the
# process refuses to start (see apps/messaging/health.py), so a lost key cannot look like a
# sent message. The console backend is allowed only when DEBUG is on, or with
# EMAIL_ALLOW_CONSOLE=true.
EMAIL_BACKEND = env(
    "EMAIL_BACKEND", default="django.core.mail.backends.smtp.EmailBackend"
)
EMAIL_ALLOW_CONSOLE = env.bool("EMAIL_ALLOW_CONSOLE", default=False)
EMAIL_HOST = env("EMAIL_HOST", default="")
EMAIL_PORT = env.int("EMAIL_PORT", default=587)
EMAIL_HOST_USER = env("EMAIL_HOST_USER", default="")
EMAIL_HOST_PASSWORD = env("EMAIL_HOST_PASSWORD", default="")
EMAIL_USE_TLS = env.bool("EMAIL_USE_TLS", default=True)
EMAIL_USE_SSL = env.bool("EMAIL_USE_SSL", default=False)
# Optional HTTPS mail delivery through Resend, without an SMTP server. Set
# EMAIL_BACKEND=apps.messaging.email_backend.ResendEmailBackend and RESEND_API_KEY.
RESEND_API_KEY = env("RESEND_API_KEY", default="")
RESEND_API_URL = env("RESEND_API_URL", default="https://api.resend.com/emails")
EMAIL_TIMEOUT_SECONDS = env.int("EMAIL_TIMEOUT_SECONDS", default=15)
DEFAULT_FROM_EMAIL = env(
    "DEFAULT_FROM_EMAIL", default="Nurture Homecare <no-reply@nurturehomecare.co.ke>"
)
PASSWORD_RESET_TIMEOUT_SECONDS = env.int("PASSWORD_RESET_TIMEOUT_SECONDS", default=3600)
EMAIL_VERIFICATION_TIMEOUT_SECONDS = env.int(
    "EMAIL_VERIFICATION_TIMEOUT_SECONDS", default=86400
)

# Credential documents are encrypted in the application before they touch disk. Use a separate
# Fernet key in production; the MFA key is a documented fallback for a single-key deployment.
DOCUMENT_ENCRYPTION_KEY = env("DOCUMENT_ENCRYPTION_KEY", default="")
DOCUMENT_MAX_BYTES = env.int("DOCUMENT_MAX_BYTES", default=5 * 1024 * 1024)

# Retention periods for records that are not part of the clinical or audit record, in days.
RETENTION_SESSION_DAYS = env.int("RETENTION_SESSION_DAYS", default=90)
RETENTION_TOKEN_DAYS = env.int("RETENTION_TOKEN_DAYS", default=30)
RETENTION_NOTIFICATION_DAYS = env.int("RETENTION_NOTIFICATION_DAYS", default=180)
RETENTION_MESSAGE_DAYS = env.int("RETENTION_MESSAGE_DAYS", default=180)

# Email and SMS. Email uses the Django backend above (console in development, SMTP in
# production). SMS needs a provider URL and key; without them messages are logged as skipped,
# never pretended to be sent.
SMS_GATEWAY_URL = env("SMS_GATEWAY_URL", default="")
SMS_API_KEY = env("SMS_API_KEY", default="")
SMS_SENDER_ID = env("SMS_SENDER_ID", default="NURTURE")
SMS_TIMEOUT_SECONDS = env.int("SMS_TIMEOUT_SECONDS", default=15)
# The public office number. Patients see it as a call-back link when a text cannot be sent.
OFFICE_PHONE = env("OFFICE_PHONE", default="+254 700 000 000")
MESSAGING_MAX_ATTEMPTS = env.int("MESSAGING_MAX_ATTEMPTS", default=4)
MESSAGING_RETRY_BASE_SECONDS = env.int("MESSAGING_RETRY_BASE_SECONDS", default=300)
REMINDER_LEAD_HOURS = env.int("REMINDER_LEAD_HOURS", default=24)

CELERY_BEAT_SCHEDULE = {
    "deliver-queued-messages": {
        "task": "messaging.sweep_due",
        "schedule": 300.0,
    },
    "send-visit-reminders": {
        "task": "messaging.visit_reminders",
        "schedule": 900.0,
    },
}

SPECTACULAR_SETTINGS = {
    "TITLE": "Nurture Homecare API",
    "DESCRIPTION": "Nurse-led home care platform API. Nairobi, Kenya.",
    "VERSION": "1.0.0",
    "SERVE_INCLUDE_SCHEMA": False,
    "COMPONENT_SPLIT_REQUEST": True,
    "SCHEMA_PATH_PREFIX": "/api/v1",
}

# Logs are written as JSON lines to disk, so a shipper can forward them unchanged.
# scripts/ship-logs.sh sends new lines to LOG_SHIP_URL and keeps a byte checkpoint.
LOG_DIR = env("LOG_DIR", default=str(BASE_DIR / "logs"))
LOG_FILE = env("LOG_FILE", default=os.path.join(LOG_DIR, "application.jsonl"))
LOG_SHIP_URL = env("LOG_SHIP_URL", default="")
LOG_SHIP_TOKEN = env("LOG_SHIP_TOKEN", default="")

LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "formatters": {
        "standard": {
            "format": "%(asctime)s %(levelname)s %(name)s %(message)s",
        },
        "json": {"()": "apps.core.logging.JsonFormatter"},
    },
    "handlers": {
        "console": {
            "class": "logging.StreamHandler",
            "formatter": "standard",
        },
        "json_file": {
            "class": "apps.core.logging.JsonFileHandler",
            "filename": LOG_FILE,
            "formatter": "json",
            "maxBytes": env.int("LOG_FILE_MAX_BYTES", default=20 * 1024 * 1024),
            "backupCount": env.int("LOG_FILE_BACKUPS", default=5),
        },
    },
    "root": {
        "handlers": ["console", "json_file"],
        "level": env("LOG_LEVEL", default="INFO"),
    },
    "loggers": {
        "django.security": {"handlers": ["console", "json_file"], "level": "WARNING", "propagate": False},
        "apps": {"handlers": ["console", "json_file"], "level": "INFO", "propagate": False},
    },
}

SECURE_CONTENT_TYPE_NOSNIFF = True
SECURE_REFERRER_POLICY = "same-origin"
X_FRAME_OPTIONS = "DENY"
SESSION_COOKIE_HTTPONLY = True
SESSION_COOKIE_SAMESITE = "Lax"
CSRF_COOKIE_HTTPONLY = False
CSRF_COOKIE_SECURE = env.bool("CSRF_COOKIE_SECURE", default=not DEBUG)
DATA_UPLOAD_MAX_MEMORY_SIZE = 5 * 1024 * 1024
