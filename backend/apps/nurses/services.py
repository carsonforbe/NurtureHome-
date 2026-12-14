"""Assignment rules for nurses. All capacity and availability checks happen here."""
from datetime import date

from django.db import connection, transaction
from django.db.models import Q
from django.utils import timezone

from apps.audit.services import record as audit_record
from apps.bookings.constants import WINDOW_BY_KEY
from apps.bookings.models import Appointment, AppointmentStatus
from apps.core.api_errors import BusinessError, ConflictError
from apps.messaging.events import queue_appointment_message
from apps.messaging.models import MessageKind
from apps.nurses.models import NurseProfile, NurseTimeOff
from apps.notifications.models import NotificationKind
from apps.notifications.services import notify

from .models import NurseAvailability


def available_for(nurse, on_date: date, window_key: str) -> bool:
    """True when a nurse has a weekly window and no time off for this visit window."""
    window = WINDOW_BY_KEY.get(window_key)
    if window is None:
        return False
    if on_date.weekday() == 6:
        return False
    has_window = NurseAvailability.objects.filter(
        profile__user=nurse,
        weekday=on_date.weekday(),
        start_time__lt=window["end"],
        end_time__gt=window["start"],
    ).exists()
    if not has_window:
        return False
    on_leave = NurseTimeOff.objects.filter(
        profile__user=nurse, start_date__lte=on_date, end_date__gte=on_date
    ).exists()
    return not on_leave


def assign_appointment(*, appointment: Appointment, nurse, actor, request=None) -> Appointment:
    """Assign or reassign a requested visit. The caller must be an administrator."""
    from apps.visits.models import Visit

    with transaction.atomic():
        appointment = (
            Appointment.objects.select_for_update()
            .select_related("recipient", "service", "area")
            .get(pk=appointment.pk)
        )
        if appointment.status not in (AppointmentStatus.REQUESTED, AppointmentStatus.CONFIRMED):
            raise ConflictError(
                "This appointment can no longer be assigned.", code="appointment_not_assignable"
            )
        visit = Visit.objects.select_for_update().filter(appointment=appointment).first()
        if visit is not None and visit.status != "scheduled":
            raise ConflictError(
                "The nurse has already started this visit. Reassignment is closed.",
                code="visit_already_started",
            )
        if getattr(nurse, "role", "") != "nurse":
            raise BusinessError("Choose a nurse account.", code="invalid_nurse")
        profile = (
            NurseProfile.objects.select_related("user").filter(user=nurse).first()
        )
        if profile is None:
            raise BusinessError("This nurse has no professional profile.", code="nurse_profile_missing")
        if not profile.is_assignable:
            raise ConflictError(profile.assignability_reason, code="nurse_not_assignable")
        if not available_for(nurse, appointment.scheduled_date, appointment.time_window):
            raise ConflictError(
                "The nurse is not available for this date and window.",
                code="nurse_not_available",
            )

        # Serialise assignment for one nurse in one slot.
        with connection.cursor() as cursor:
            cursor.execute(
                "SELECT pg_advisory_xact_lock(hashtext(%s))",
                [
                    f"nurse-assignment:{nurse.pk}:{appointment.scheduled_date.isoformat()}:{appointment.time_window}"
                ],
            )
        clash = (
            Visit.objects.filter(
                nurse=nurse,
                status__in=["scheduled", "en_route", "in_progress"],
                appointment__scheduled_date=appointment.scheduled_date,
                appointment__time_window=appointment.time_window,
            )
            .exclude(appointment=appointment)
            .exists()
        )
        if clash:
            raise ConflictError(
                "This nurse already has a visit in that window.", code="nurse_double_booked"
            )

        if visit is None:
            visit = Visit.objects.create(appointment=appointment, nurse=nurse)
        else:
            visit.nurse = nurse
            visit.save(update_fields=["nurse", "updated_at"])

        appointment.assigned_nurse = nurse
        appointment.status = AppointmentStatus.CONFIRMED
        appointment.save(update_fields=["assigned_nurse", "status", "updated_at"])

        audit_record(
            action="visit.assigned",
            request=request,
            actor=actor,
            target_type="appointment",
            target_id=appointment.reference,
            metadata={
                "nurse_id": str(nurse.pk),
                "nurse_name": nurse.full_name,
                "scheduled_date": appointment.scheduled_date.isoformat(),
                "time_window": appointment.time_window,
            },
        )
        window = WINDOW_BY_KEY[appointment.time_window]["label"]
        notify(
            user=nurse,
            kind=NotificationKind.NURSE_ASSIGNED,
            title="New visit assigned",
            body=(
                f"Visit {appointment.reference} on {appointment.scheduled_date:%d %b %Y}, "
                f"{window}, in {appointment.area.name}."
            ),
            link=f"/app/nurse/visits/{appointment.reference}",
        )
        notify(
            user=appointment.owner,
            kind=NotificationKind.APPOINTMENT_CONFIRMED,
            title="Visit confirmed",
            body=(
                f"Visit {appointment.reference} is confirmed with {nurse.full_name} on "
                f"{appointment.scheduled_date:%d %b %Y}, {window}."
            ),
            link="/app/appointments",
        )
        queue_appointment_message(appointment, MessageKind.BOOKING_CONFIRMED)
        queue_appointment_message(appointment, MessageKind.NURSE_ASSIGNED, audience="nurse")
        return appointment


def nurses_available_now() -> list[NurseProfile]:
    today = timezone.localdate()
    return [
        profile
        for profile in NurseProfile.objects.select_related("user").all()
        if profile.is_assignable and not NurseTimeOff.objects.filter(
            profile=profile, start_date__lte=today, end_date__gte=today
        ).exists()
    ]
