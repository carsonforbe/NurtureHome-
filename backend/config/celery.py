"""Celery application. Redis is the broker in every non-local environment."""
import os

from celery import Celery

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings.dev")

app = Celery("mobile_nurse")
app.config_from_object("django.conf:settings", namespace="CELERY")
app.autodiscover_tasks()
