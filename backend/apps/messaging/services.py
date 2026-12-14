"""Queueing and delivery of email and SMS messages.

Queueing never raises into the caller: a failed message must not roll back a booking. Delivery
is attempted by a Celery task, and the row always records what happened.
"""
import logging
from datetime import timedelta

from django.conf import settings
from django.core.mail import EmailMultiAlternatives
from django.db import transaction
from django.db.models import F, Q
from django.template import Context, Template, TemplateSyntaxError
from django.utils import timezone

from apps.notifications.models import NotificationPreference

from .models import (
    DeliveryStatus,
    MessageChannel,
    MessageKind,
    MessageTemplate,
    OutboundMessage,
)
from .sms import SmsNotConfigured, SmsPermanentError, SmsTemporaryError, send_sms
from .templates import ALLOWED_CONTEXT_KEYS, OFFICE_PHONE, SMS_LIMIT

logger = logging.getLogger("apps.messaging")

def _preference(user) -> NotificationPreference:
    preference, _ = NotificationPreference.objects.get_or_create(user=user)
    return preference


def _preference_block(user, kind: str, channel: str) -> str:
    """Return a reason when the account has turned this channel off, else an empty string."""
    preference = _preference(user)
    if channel == MessageChannel.EMAIL and not preference.email_enabled:
        return "Email updates are turned off for this account."
    if channel == MessageChannel.SMS and not preference.sms_enabled:
        return "SMS updates are turned off for this account."
    if kind == MessageKind.VISIT_REMINDER:
        if not preference.visit_reminders:
            return "Visit reminders are turned off for this account."
    elif not preference.appointment_updates:
        return "Appointment updates are turned off for this account."
    return ""


def base_context(user) -> dict:
    first_name = ""
    if user is not None:
        first_name = (user.full_name or "").split(" ")[0] or user.email
    return {
        "first_name": first_name,
        "office_phone": OFFICE_PHONE,
        "reason": "",
    }


def _limited(context: dict) -> dict:
    """Keep only approved placeholders, as text. Nothing clinical can pass through."""
    return {
        key: "" if value is None else str(value)
        for key, value in context.items()
        if key in ALLOWED_CONTEXT_KEYS
    }


def render(template: MessageTemplate, context: dict) -> str:
    return Template(template.body).render(Context(_limited(context))).strip()


def queue_message(
    *,
    user,
    kind: str,
    context: dict,
    appointment=None,
    phone: str = "",
    email: str = "",
    dedupe_key: str = "",
    channels=(MessageChannel.EMAIL, MessageChannel.SMS),
) -> list[OutboundMessage]:
    """Create one outbox row per channel, then ask the worker to deliver it.

    Returns the rows that were created. Never raises: messaging problems are logged.
    """
    if user is None:
        return []
    full_context = {**base_context(user), **{k: v for k, v in context.items() if v is not None}}
    created: list[OutboundMessage] = []
    try:
        templates = {
            template.channel: template
            for template in MessageTemplate.objects.filter(key=kind, is_active=True)
        }
    except Exception:  # pragma: no cover - database unavailable or migrations missing
        logger.exception("Could not read templates for %s", kind)
        return []
    for channel in channels:
        template = templates.get(channel)
        if template is None:
            continue
        address = (email if channel == MessageChannel.EMAIL else phone).strip()
        if not address:
            address = (user.email if channel == MessageChannel.EMAIL else user.phone) or ""
        try:
            body = render(template, full_context)
            subject = (
                Template(template.subject or "").render(Context(_limited(full_context))).strip()
                if channel == MessageChannel.EMAIL
                else ""
            )
        except TemplateSyntaxError as exc:
            logger.error("Template %s/%s could not be rendered: %s", kind, channel, exc)
            continue
        except ValueError:
            logger.exception("Template %s/%s could not be rendered", kind, channel)
            continue
        key = f"{dedupe_key}:{channel}" if dedupe_key else None
        blocked = _preference_block(user, kind, channel)
        if blocked:
            status = DeliveryStatus.SUPPRESSED
            error = blocked
        elif not address:
            status = DeliveryStatus.SKIPPED
            error = "No email address on the account." if channel == MessageChannel.EMAIL else "No mobile number on the account."
        elif channel == MessageChannel.SMS and len(body) > SMS_LIMIT:
            status = DeliveryStatus.SKIPPED
            error = f"SMS text is longer than {SMS_LIMIT} characters."
        else:
            status = DeliveryStatus.QUEUED
            error = ""
        try:
            if key:
                message, was_created = OutboundMessage.objects.get_or_create(
                    dedupe_key=key,
                    defaults={
                        "user": user,
                        "appointment": appointment,
                        "channel": channel,
                        "kind": kind,
                        "to_address": address[:254],
                        "subject": subject[:200],
                        "body": body,
                        "status": status,
                        "last_error": error,
                    },
                )
            else:
                message = OutboundMessage.objects.create(
                    user=user,
                    appointment=appointment,
                    channel=channel,
                    kind=kind,
                    to_address=address[:254],
                    subject=subject[:200],
                    body=body,
                    status=status,
                    last_error=error,
                )
                was_created = True
        except Exception:  # pragma: no cover - defensive
            logger.exception("Could not queue %s message for user %s", channel, user.pk)
            continue
        if not was_created:
            continue
        created.append(message)
        if status == DeliveryStatus.QUEUED:
            _dispatch(message)
    return created


def _dispatch(message: OutboundMessage) -> None:
    """Ask the worker to deliver after the current transaction commits."""
    from .tasks import deliver_message_task

    pk = str(message.pk)

    def send():
        try:
            deliver_message_task.delay(pk)
        except Exception:  # pragma: no cover - broker unavailable; the sweeper will retry
            logger.exception("Could not hand message %s to the worker", pk)

    transaction.on_commit(send)


DELIVERY_LEASE_MINUTES = 5


def deliver_message(message: OutboundMessage, *, now=None) -> OutboundMessage:
    """Claim one delivery, call the provider, then record the result.

    The claim is a conditional update, so the network call is never made while a database
    row is locked. The claim also sets a short lease, so two workers do not send the same
    message. A crash after the claim leaves a lease that expires and the row is tried again.
    """
    now = now or timezone.now()
    provider = "email" if message.channel == MessageChannel.EMAIL else "sms"
    claimed = (
        OutboundMessage.objects.filter(pk=message.pk, status=DeliveryStatus.QUEUED)
        .filter(Q(next_attempt_at__isnull=True) | Q(next_attempt_at__lte=now))
        .update(
            attempts=F("attempts") + 1,
            provider=provider,
            next_attempt_at=now + timedelta(minutes=DELIVERY_LEASE_MINUTES),
        )
    )
    fresh = OutboundMessage.objects.filter(pk=message.pk).first()
    if not claimed or fresh is None:
        return fresh or message

    try:
        if fresh.channel == MessageChannel.EMAIL:
            from .email import render_email_html

            subject = fresh.subject or "Nurture Homecare Services"
            email = EmailMultiAlternatives(
                subject,
                fresh.body,
                settings.DEFAULT_FROM_EMAIL,
                [fresh.to_address],
            )
            email.attach_alternative(render_email_html(subject=subject, body=fresh.body), "text/html")
            email.send(fail_silently=False)
            reference = ""
        else:
            reference = send_sms(to=fresh.to_address, message=fresh.body)
    except SmsNotConfigured as exc:
        fresh.status = DeliveryStatus.SKIPPED
        fresh.last_error = str(exc)[:500]
        fresh.next_attempt_at = None
    except SmsPermanentError as exc:
        fresh.status = DeliveryStatus.FAILED
        fresh.last_error = str(exc)[:500]
        fresh.next_attempt_at = None
    except SmsTemporaryError as exc:
        _retry_later(fresh, str(exc), now)
    except Exception as exc:  # email errors and anything unexpected
        _retry_later(fresh, f"{type(exc).__name__}: {exc}", now)
    else:
        fresh.status = DeliveryStatus.SENT
        fresh.last_error = ""
        fresh.provider_reference = reference[:120]
        fresh.sent_at = now
        fresh.next_attempt_at = None
    fresh.save(
        update_fields=[
            "attempts",
            "status",
            "last_error",
            "provider",
            "provider_reference",
            "sent_at",
            "next_attempt_at",
            "updated_at",
        ]
    )
    return fresh


def _retry_later(message: OutboundMessage, error: str, now) -> None:
    message.last_error = error[:500]
    if message.attempts >= settings.MESSAGING_MAX_ATTEMPTS:
        message.status = DeliveryStatus.FAILED
        message.next_attempt_at = None
        return
    message.status = DeliveryStatus.QUEUED
    minutes = settings.MESSAGING_RETRY_BASE_SECONDS * (2 ** (message.attempts - 1)) // 60
    message.next_attempt_at = now + timedelta(minutes=max(minutes, 1))


def retry_message(message: OutboundMessage) -> OutboundMessage:
    """Put a failed or skipped message back in the queue for one more try.

    A message suppressed by the account holder's preference is never retried, because that
    would break their opt-out. The view refuses it before this function is reached.
    """
    with transaction.atomic():
        message = OutboundMessage.objects.select_for_update().get(pk=message.pk)
        if message.status in (DeliveryStatus.SENT, DeliveryStatus.SUPPRESSED):
            return message
        message.status = DeliveryStatus.QUEUED
        message.last_error = ""
        message.next_attempt_at = None
        message.save(update_fields=["status", "last_error", "next_attempt_at", "updated_at"])
    _dispatch(message)
    return message


def deliver_due(*, limit: int = 100, now=None) -> int:
    """Deliver queued messages whose retry time has arrived. Used by a Celery beat task."""
    now = now or timezone.now()
    due = list(
        OutboundMessage.objects.filter(status=DeliveryStatus.QUEUED)
        .filter(Q(next_attempt_at__isnull=True) | Q(next_attempt_at__lte=now))
        .order_by("queued_at")[:limit]
    )
    delivered = 0
    for message in due:
        deliver_message(message, now=now)
        delivered += 1
    return delivered


def visit_reminders(*, now=None) -> dict:
    """Send one reminder per upcoming visit, at most once per appointment."""
    from apps.bookings.models import Appointment, AppointmentStatus
    from apps.bookings.services import window_start

    from .events import appointment_context

    now = now or timezone.now()
    horizon = now + timedelta(hours=settings.REMINDER_LEAD_HOURS)
    candidates = (
        Appointment.objects.filter(
            status__in=[AppointmentStatus.CONFIRMED, AppointmentStatus.REQUESTED],
            scheduled_date__gte=timezone.localdate(now),
            scheduled_date__lte=timezone.localdate(horizon),
        )
        .select_related("owner", "assigned_nurse", "area")
    )
    queued = 0
    skipped = 0
    for appointment in candidates:
        start = window_start(appointment.scheduled_date, appointment.time_window)
        if not (now < start <= horizon):
            continue
        context = appointment_context(appointment)
        rows = queue_message(
            user=appointment.owner,
            kind=MessageKind.VISIT_REMINDER,
            context=context,
            appointment=appointment,
            phone=appointment.contact_phone,
            dedupe_key=f"reminder:{appointment.reference}",
            channels=(MessageChannel.EMAIL, MessageChannel.SMS),
        )
        if rows:
            queued += 1
        else:
            skipped += 1
    return {"queued": queued, "skipped": skipped}
