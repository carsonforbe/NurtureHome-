"""Approved message text.

These rows are copied into the database once by migration ``0002_seed_templates`` and can then
be edited by an administrator. Only non-clinical booking facts appear here. SMS bodies stay
under the 320-character limit, so no clinical narrative can fit even by mistake.
"""
from django.conf import settings

from .models import MessageChannel, MessageKind

OFFICE_PHONE = getattr(settings, "OFFICE_PHONE", "+254 700 000 000")
SMS_LIMIT = 320

TEMPLATES = [
    {
        "key": MessageKind.BOOKING_RECEIVED,
        "channel": MessageChannel.EMAIL,
        "subject": "We received your visit request {{ reference }}",
        "body": (
            "Hello {{ first_name }},\n\n"
            "We received your request {{ reference }} for {{ service }} on {{ date }}, "
            "{{ window }}.\n\n"
            "This is a request, not yet a confirmed visit. We will write again as soon as a "
            "nurse is assigned. You can also follow the request in your account.\n\n"
            "For anything urgent, call {{ office_phone }}. For an emergency call 999 or 112.\n\n"
            "Nurture Homecare Services\n"
            "Please do not reply to this email."
        ),
    },
    {
        "key": MessageKind.BOOKING_RECEIVED,
        "channel": MessageChannel.SMS,
        "subject": "",
        "body": (
            "Hello {{ first_name }}, we received your visit request {{ reference }} for {{ date }}, "
            "{{ window }}. We will confirm the nurse shortly. Nurture Homecare"
        ),
    },
    {
        "key": MessageKind.BOOKING_CONFIRMED,
        "channel": MessageChannel.EMAIL,
        "subject": "Visit {{ reference }} is confirmed for {{ date }}",
        "body": (
            "Hello {{ first_name }},\n\n"
            "Your visit {{ reference }} is confirmed.\n\n"
            "Service: {{ service }}\n"
            "Nurse: {{ nurse_name }}\n"
            "When: {{ date }}, {{ window }}\n"
            "Where: {{ address }}, {{ area }}\n\n"
            "The nurse will call the number on the booking before arrival. If you need to move "
            "the visit, do it in your account or call {{ office_phone }}.\n\n"
            "Nurture Homecare Services\n"
            "Please do not reply to this email."
        ),
    },
    {
        "key": MessageKind.BOOKING_CONFIRMED,
        "channel": MessageChannel.SMS,
        "subject": "",
        "body": (
            "Hello {{ first_name }}, visit {{ reference }} is confirmed with {{ nurse_name }} on "
            "{{ date }}, {{ window }}. Nurture Homecare"
        ),
    },
    {
        "key": MessageKind.BOOKING_RESCHEDULED,
        "channel": MessageChannel.EMAIL,
        "subject": "Visit {{ reference }} has moved to {{ date }}",
        "body": (
            "Hello {{ first_name }},\n\n"
            "Visit {{ reference }} now takes place on {{ date }}, {{ window }}.\n\n"
            "Everything else stays the same. See the visit in your account for the full details.\n\n"
            "Nurture Homecare Services\n"
            "For questions call {{ office_phone }}."
        ),
    },
    {
        "key": MessageKind.BOOKING_RESCHEDULED,
        "channel": MessageChannel.SMS,
        "subject": "",
        "body": (
            "Hello {{ first_name }}, visit {{ reference }} has moved to {{ date }}, {{ window }}. "
            "Nurture Homecare"
        ),
    },
    {
        "key": MessageKind.BOOKING_CANCELLED,
        "channel": MessageChannel.EMAIL,
        "subject": "Visit {{ reference }} is cancelled",
        "body": (
            "Hello {{ first_name }},\n\n"
            "Visit {{ reference }} on {{ date }}, {{ window }} has been cancelled.\n"
            "{{ reason }}\n\n"
            "If you need care on another day, book again in your account or call "
            "{{ office_phone }}.\n\n"
            "Nurture Homecare Services"
        ),
    },
    {
        "key": MessageKind.BOOKING_CANCELLED,
        "channel": MessageChannel.SMS,
        "subject": "",
        "body": (
            "Hello {{ first_name }}, visit {{ reference }} on {{ date }} has been cancelled. "
            "Call {{ office_phone }} to rebook. Nurture Homecare"
        ),
    },
    {
        "key": MessageKind.VISIT_REMINDER,
        "channel": MessageChannel.EMAIL,
        "subject": "Reminder: visit {{ reference }} on {{ date }}",
        "body": (
            "Hello {{ first_name }},\n\n"
            "This is a reminder of your visit {{ reference }} on {{ date }}, {{ window }}.\n\n"
            "Service: {{ service }}\n"
            "Nurse: {{ nurse_name }}\n"
            "Where: {{ address }}, {{ area }}\n\n"
            "Please make sure someone can open the door and that the contact phone is reachable. "
            "If plans changed, call {{ office_phone }}.\n\n"
            "Nurture Homecare Services\n"
            "Please do not reply to this email."
        ),
    },
    {
        "key": MessageKind.VISIT_REMINDER,
        "channel": MessageChannel.SMS,
        "subject": "",
        "body": (
            "Reminder: {{ service }} visit {{ reference }} on {{ date }}, {{ window }}. "
            "{{ nurse_name }} will come to {{ address }}. Call {{ office_phone }} if plans change."
        ),
    },
    {
        "key": MessageKind.NURSE_ASSIGNED,
        "channel": MessageChannel.EMAIL,
        "subject": "New visit {{ reference }} on {{ date }}",
        "body": (
            "Hello {{ first_name }},\n\n"
            "Visit {{ reference }} is assigned to you.\n\n"
            "Service: {{ service }}\n"
            "When: {{ date }}, {{ window }}\n"
            "Area: {{ area }}\n\n"
            "Open the nurse workspace to read the authorised patient summary and the access "
            "instructions. Do not travel if the visit has been cancelled.\n\n"
            "Nurture Homecare Services"
        ),
    },
    {
        "key": MessageKind.NURSE_ASSIGNED,
        "channel": MessageChannel.SMS,
        "subject": "",
        "body": (
            "Hello {{ first_name }}, visit {{ reference }} is yours on {{ date }}, {{ window }} in "
            "{{ area }}. Open the nurse workspace for details. Nurture Homecare"
        ),
    },
]

# Every placeholder a template may use. Anything else is rejected, which keeps clinical fields
# out of the outbox even if a template is edited carelessly.
ALLOWED_CONTEXT_KEYS = {
    "first_name",
    "reference",
    "service",
    "date",
    "window",
    "area",
    "address",
    "nurse_name",
    "reason",
    "office_phone",
}
