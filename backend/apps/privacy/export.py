"""Build one account's data for an export request.

Only the signed-in account's own records are included. Clinical notes written by a nurse are
part of the care record and are included; another person's data never is.
"""
from django.utils import timezone

from apps.bookings.models import Appointment
from apps.notifications.models import Notification
from apps.operations.models import Payment
from apps.patients.models import CareRecipient
from apps.visits.models import Visit


def build_export(user) -> dict:
    recipients = CareRecipient.objects.filter(owner=user)
    appointments = Appointment.objects.filter(owner=user).select_related("recipient", "area")
    visits = Visit.objects.filter(appointment__owner=user).select_related("nurse")
    payments = Payment.objects.filter(appointment__owner=user)
    return {
        "exported_at": timezone.now().isoformat(),
        "notice": (
            "This is a copy of the data Nurture Homecare holds about your account. "
            "Clinical and financial records stay in the care record after an erasure request, "
            "because the law requires us to keep them."
        ),
        "account": {
            "full_name": user.full_name,
            "email": user.email,
            "phone": user.phone,
            "role": user.role,
            "email_verified_at": user.email_verified_at.isoformat()
            if user.email_verified_at
            else None,
            "created_at": user.date_joined.isoformat(),
        },
        "care_recipients": [
            {
                "full_name": recipient.full_name,
                "relationship": recipient.relationship,
                "date_of_birth": recipient.date_of_birth.isoformat()
                if recipient.date_of_birth
                else None,
                "is_self": recipient.is_self,
            }
            for recipient in recipients
        ],
        "appointments": [
            {
                "reference": appointment.reference,
                "service": appointment.service_name,
                "scheduled_date": appointment.scheduled_date.isoformat(),
                "time_window": appointment.time_window,
                "status": appointment.status,
                "address": appointment.address_line1,
                "area": appointment.area_name,
                "total_kes": str(appointment.total_kes),
                "consent_version": appointment.consent_version,
                "consent_confirmed_at": appointment.consent_confirmed_at.isoformat()
                if appointment.consent_confirmed_at
                else None,
            }
            for appointment in appointments
        ],
        "visits": [
            {
                "appointment_reference": visit.appointment.reference,
                "status": visit.status,
                "nurse": visit.nurse.full_name if visit.nurse_id else None,
                "started_at": visit.started_at.isoformat() if visit.started_at else None,
                "completed_at": visit.completed_at.isoformat() if visit.completed_at else None,
                "summary": visit.summary,
            }
            for visit in visits
        ],
        "payments": [
            {
                "reference": payment.reference,
                "appointment_reference": payment.appointment.reference,
                "amount_kes": str(payment.amount_kes),
                "method": payment.method,
                "receipt_number": payment.receipt_number,
                "received_on": payment.received_on.isoformat(),
                "status": payment.status,
            }
            for payment in payments
        ],
        "notifications": Notification.objects.filter(user=user).count(),
        "outbound_messages": user.outbound_messages.count()
        if hasattr(user, "outbound_messages")
        else 0,
    }
