"""Turns appointment facts into safe message context. No clinical fields are passed in."""
from apps.bookings.constants import WINDOW_BY_KEY


def appointment_context(appointment, *, reason: str = "", nurse_name: str = "") -> dict:
    window = WINDOW_BY_KEY.get(appointment.time_window, {})
    if nurse_name:
        resolved_nurse = nurse_name
    elif appointment.assigned_nurse_id and appointment.assigned_nurse:
        resolved_nurse = appointment.assigned_nurse.full_name
    else:
        resolved_nurse = "the nurse"
    return {
        "reference": appointment.reference,
        "service": appointment.service_name,
        "date": appointment.scheduled_date.strftime("%a %d %b %Y"),
        "window": window.get("label", appointment.time_window),
        "area": appointment.area_name,
        "address": appointment.address_line1,
        "nurse_name": resolved_nurse,
        "reason": reason,
    }


def queue_appointment_message(
    appointment,
    kind: str,
    *,
    audience: str = "owner",
    reason: str = "",
    dedupe_key: str = "",
):
    """Queue an email and SMS about an appointment for the family or the assigned nurse."""
    from .models import MessageChannel
    from .services import queue_message

    if audience == "nurse":
        user = appointment.assigned_nurse
        phone = getattr(user, "phone", "") if user else ""
        email = getattr(user, "email", "") if user else ""
    else:
        user = appointment.owner
        phone = appointment.contact_phone or getattr(user, "phone", "")
        email = getattr(user, "email", "")
    if user is None:
        return []
    context = appointment_context(appointment, reason=reason)
    return queue_message(
        user=user,
        kind=kind,
        context=context,
        appointment=appointment,
        phone=phone,
        email=email,
        dedupe_key=dedupe_key,
        channels=(MessageChannel.EMAIL, MessageChannel.SMS),
    )
