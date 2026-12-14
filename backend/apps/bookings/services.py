"""Availability and booking rules. All decisions are made on the server."""
import secrets
from datetime import date, datetime, timedelta

from django.conf import settings
from django.db import IntegrityError, connection, transaction
from django.utils import timezone

from apps.core.api_errors import BusinessError, ConflictError
from apps.catalogue.models import ServiceArea
from apps.messaging.events import queue_appointment_message
from apps.messaging.models import MessageKind
from apps.notifications.models import NotificationKind
from apps.notifications.services import notify

from .constants import TIME_WINDOWS, WINDOW_BY_KEY
from .models import Appointment, AppointmentStatus


def active_appointments():
    return Appointment.objects.filter(
        status__in=[AppointmentStatus.REQUESTED, AppointmentStatus.CONFIRMED]
    )


def window_start(on_date: date, window_key: str) -> datetime:
    window = WINDOW_BY_KEY[window_key]
    naive = datetime.combine(on_date, window["start"])
    return timezone.make_aware(naive, timezone.get_current_timezone())


def earliest_bookable_start() -> datetime:
    return timezone.now() + timedelta(hours=settings.BOOKING_LEAD_HOURS)


def valid_booking_date(on_date: date) -> bool:
    """Monday to Saturday, inside the booking horizon."""
    today = timezone.localdate()
    return (
        on_date <= today + timedelta(days=settings.BOOKING_HORIZON_DAYS)
        and on_date >= today
        and on_date.weekday() != 6  # Sunday
    )


def remaining_capacity(on_date: date, window_key: str) -> int:
    booked = active_appointments().filter(
        scheduled_date=on_date, time_window=window_key
    ).count()
    return max(settings.BOOKING_WINDOW_CAPACITY - booked, 0)


def availability(date_from: date | None = None, date_to: date | None = None) -> dict:
    today = timezone.localdate()
    first = date_from or today
    last = date_to or min(today + timedelta(days=13), today + timedelta(days=settings.BOOKING_HORIZON_DAYS))
    first = max(first, today)
    last = min(last, today + timedelta(days=settings.BOOKING_HORIZON_DAYS))
    if last < first:
        raise BusinessError("The date range is outside the booking window.", code="invalid_date_range")
    if (last - first).days > 31:
        raise BusinessError("Choose a date range of 31 days or less.", code="date_range_too_long")

    cutoff = earliest_bookable_start()
    days = []
    current = first
    while current <= last:
        if current.weekday() != 6:
            windows = []
            for window in TIME_WINDOWS:
                if first == today or current == today:
                    if window_start(current, window["key"]) <= cutoff:
                        continue
                remaining = remaining_capacity(current, window["key"])
                if remaining > 0:
                    windows.append(
                        {
                            "key": window["key"],
                            "label": window["label"],
                            "start": window["start"].strftime("%H:%M"),
                            "end": window["end"].strftime("%H:%M"),
                            "remaining": remaining,
                        }
                    )
            if windows:
                days.append(
                    {
                        "date": current.isoformat(),
                        "weekday": current.strftime("%A"),
                        "windows": windows,
                    }
                )
        current += timedelta(days=1)

    return {
        "date_from": first.isoformat(),
        "date_to": last.isoformat(),
        "capacity_per_window": settings.BOOKING_WINDOW_CAPACITY,
        "windows": [
            {"key": w["key"], "label": w["label"], "start": w["start"].strftime("%H:%M"), "end": w["end"].strftime("%H:%M")}
            for w in TIME_WINDOWS
        ],
        "days": days,
    }


def generate_reference() -> str:
    stamp = timezone.localtime().strftime("%y%m%d")
    token = "".join(secrets.choice("ABCDEFGHJKLMNPQRSTUVWXYZ23456789") for _ in range(6))
    return f"NHC-{stamp}-{token}"


def create_appointment(*, owner, recipient, service, area: ServiceArea, scheduled_date, time_window, **fields) -> Appointment:
    if not valid_booking_date(scheduled_date):
        raise BusinessError(
            "Choose a date within the next 14 days. We do not visit on Sundays.",
            code="invalid_booking_date",
        )
    if scheduled_date == timezone.localdate() and window_start(scheduled_date, time_window) <= earliest_bookable_start():
        raise BusinessError(
            f"Choose a later time. We need at least {settings.BOOKING_LEAD_HOURS} hours notice.",
            code="booking_too_soon",
        )

    delivery_fee = area.delivery_fee_kes
    total = service.price_kes + delivery_fee

    for _attempt in range(5):
        reference = generate_reference()
        try:
            with transaction.atomic():
                # Serialise capacity checks for the same slot.
                with connection.cursor() as cursor:
                    cursor.execute(
                        "SELECT pg_advisory_xact_lock(hashtext(%s))",
                        [f"appointment:{scheduled_date.isoformat()}:{time_window}"],
                    )
                if remaining_capacity(scheduled_date, time_window) <= 0:
                    raise ConflictError(
                        "That time is now fully booked. Choose another window.",
                        code="slot_full",
                    )
                appointment = Appointment.objects.create(
                    reference=reference,
                    owner=owner,
                    recipient=recipient,
                    service=service,
                    service_name=service.name,
                    service_slug=service.slug,
                    duration_minutes=service.duration_minutes,
                    area=area,
                    area_name=area.name,
                    scheduled_date=scheduled_date,
                    time_window=time_window,
                    price_kes=service.price_kes,
                    delivery_fee_kes=delivery_fee,
                    total_kes=total,
                    consent_confirmed_at=timezone.now(),
                    consent_version=settings.BOOKING_CONSENT_VERSION,
                    **fields,
                )
                notify(
                    user=owner,
                    kind=NotificationKind.APPOINTMENT_REQUESTED,
                    title="Visit requested",
                    body=(
                        f"We received your request {appointment.reference} for "
                        f"{appointment.scheduled_date:%d %b %Y}, "
                        f"{WINDOW_BY_KEY[time_window]['label']}."
                    ),
                    link="/app/appointments",
                )
                queue_appointment_message(appointment, MessageKind.BOOKING_RECEIVED)
                return appointment
        except IntegrityError:
            continue
    raise ConflictError("Could not create a booking reference. Try again.", code="reference_error")
