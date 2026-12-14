"""Celery tasks for email and SMS delivery and visit reminders."""
import logging

from celery import shared_task

from .models import OutboundMessage
from .services import deliver_due, deliver_message, visit_reminders

logger = logging.getLogger("apps.messaging")


@shared_task(name="messaging.deliver_message")
def deliver_message_task(message_id: str) -> str:
    message = OutboundMessage.objects.filter(pk=message_id).first()
    if message is None:
        return "missing"
    result = deliver_message(message)
    return result.status


@shared_task(name="messaging.sweep_due")
def sweep_due_messages_task() -> int:
    return deliver_due()


@shared_task(name="messaging.visit_reminders")
def send_visit_reminders_task() -> dict:
    result = visit_reminders()
    logger.info("Visit reminders queued: %s", result)
    return result
