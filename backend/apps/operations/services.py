"""Administrative operations. Every function here is authorised by an administrator role.

Rules are enforced here so that no client can bypass them.
"""
import secrets
from datetime import date
from decimal import Decimal

from django.db import transaction
from django.utils import timezone
from django.utils.text import slugify

from apps.accounts.models import UserSession
from apps.audit.services import record as audit_record
from apps.bookings.constants import WINDOW_BY_KEY
from apps.bookings.models import Appointment, AppointmentStatus
from apps.bookings.services import valid_booking_date
from apps.catalogue.models import Service, ServiceArea
from apps.core.api_errors import BusinessError, ConflictError
from apps.messaging.events import queue_appointment_message
from apps.messaging.models import MessageKind
from apps.notifications.models import NotificationKind
from apps.notifications.services import notify
from apps.nurses.models import CredentialStatus, NurseCredential, NurseProfile
from apps.nurses.services import available_for
from apps.visits.models import Visit, VisitStatus

from .models import Complaint, ComplaintStatus, Payment, PaymentMethod, PaymentStatus


def next_reference(prefix: str, model) -> str:
    """A unique, human-quotable reference such as PAY-261213-4F19AC."""
    stamp = timezone.localdate().strftime("%y%m%d")
    for _attempt in range(20):
        candidate = f"{prefix}-{stamp}-{secrets.token_hex(3).upper()}"
        if not model.objects.filter(reference=candidate).exists():
            return candidate
    raise BusinessError("Could not create a reference. Try again.", code="reference_failed")


_reference = next_reference


# --------------------------------------------------------------------------- accounts


def set_user_active(*, user, active: bool, actor, request=None, reason: str = ""):
    """Suspend or restore an account. Suspension ends every session immediately."""
    if user.pk == actor.pk:
        raise BusinessError(
            "You cannot change your own account status.", code="cannot_change_self"
        )
    if user.is_admin and not active:
        raise ConflictError(
            "Administrator accounts are managed outside this dashboard.",
            code="cannot_suspend_admin",
        )
    if user.is_active == active:
        return user
    with transaction.atomic():
        user.is_active = active
        if not active:
            user.auth_version += 1
            user.save(update_fields=["is_active", "auth_version", "updated_at"])
            UserSession.objects.filter(user=user, revoked_at__isnull=True).update(
                revoked_at=timezone.now()
            )
        else:
            user.save(update_fields=["is_active", "updated_at"])
        audit_record(
            action="account.reactivated" if active else "account.suspended",
            request=request,
            actor=actor,
            target_type="user",
            target_id=str(user.pk),
            metadata={"email": user.email, "reason": reason},
        )
    return user


# --------------------------------------------------------------------------- nurses


def review_credential(
    *, credential: NurseCredential, approve: bool, note: str, actor, request=None
) -> NurseCredential:
    with transaction.atomic():
        credential = NurseCredential.objects.select_for_update().get(pk=credential.pk)
        if credential.status != CredentialStatus.PENDING:
            raise ConflictError(
                "This credential has already been reviewed.", code="credential_reviewed"
            )
        credential.status = CredentialStatus.VERIFIED if approve else CredentialStatus.REJECTED
        credential.verified_at = timezone.now() if approve else None
        credential.verified_by = actor
        credential.review_note = note
        credential.save(
            update_fields=["status", "verified_at", "verified_by", "review_note", "updated_at"]
        )
        audit_record(
            action="credential.verified" if approve else "credential.rejected",
            request=request,
            actor=actor,
            target_type="nurse_credential",
            target_id=str(credential.pk),
            metadata={
                "kind": credential.kind,
                "profile_id": str(credential.profile_id),
                "note": note,
            },
        )
    notify(
        user=credential.profile.user,
        kind=NotificationKind.CREDENTIAL_UPDATE,
        title="Credential verified" if approve else "Credential needs attention",
        body=(
            f"Your {credential.get_kind_display().lower()} was verified."
            if approve
            else f"Your {credential.get_kind_display().lower()} was not accepted. {note}".strip()
        ),
        link="/app/nurse/profile",
    )
    return credential


def set_nurse_verification(
    *, profile: NurseProfile, verified: bool, note: str, actor, request=None
) -> NurseProfile:
    with transaction.atomic():
        profile = NurseProfile.objects.select_for_update().get(pk=profile.pk)
        if verified:
            licence = profile.current_license
            if licence is None:
                raise ConflictError(
                    "Verify a current nursing licence before approving this profile.",
                    code="licence_required",
                )
            profile.verified_at = timezone.now()
            profile.verified_by = actor
        else:
            profile.verified_at = None
            profile.verified_by = None
        profile.verification_note = note
        profile.save(
            update_fields=["verified_at", "verified_by", "verification_note", "updated_at"]
        )
        audit_record(
            action="nurse.verified" if verified else "nurse.verification_revoked",
            request=request,
            actor=actor,
            target_type="nurse_profile",
            target_id=str(profile.pk),
            metadata={"user_id": str(profile.user_id), "note": note},
        )
    notify(
        user=profile.user,
        kind=NotificationKind.CREDENTIAL_UPDATE,
        title="Profile verified" if verified else "Verification withdrawn",
        body=(
            "Your profile is verified. You can receive visits when your availability is set."
            if verified
            else "An administrator withdrew your profile verification. Check your credentials."
        ),
        link="/app/nurse/profile",
    )
    return profile


# --------------------------------------------------------------------------- bookings


def business_cancel_appointment(
    *, appointment: Appointment, reason: str, actor, request=None
) -> Appointment:
    with transaction.atomic():
        appointment = Appointment.objects.select_for_update().get(pk=appointment.pk)
        if appointment.status not in (AppointmentStatus.REQUESTED, AppointmentStatus.CONFIRMED):
            raise ConflictError(
                "This appointment can no longer be cancelled.", code="appointment_not_cancellable"
            )
        visit = Visit.objects.select_for_update().filter(appointment=appointment).first()
        if visit is not None and visit.status not in (VisitStatus.SCHEDULED,):
            raise ConflictError(
                "The visit has already started. Record the clinical outcome instead.",
                code="visit_already_started",
            )
        appointment.status = AppointmentStatus.CANCELLED_BY_BUSINESS
        appointment.cancellation_reason = reason
        appointment.cancelled_at = timezone.now()
        appointment.save(
            update_fields=["status", "cancellation_reason", "cancelled_at", "updated_at"]
        )
        if visit is not None:
            visit.status = VisitStatus.MISSED
            visit.missed_reason = reason[:300]
            visit.save(update_fields=["status", "missed_reason", "updated_at"])
        audit_record(
            action="appointment.cancelled_by_business",
            request=request,
            actor=actor,
            target_type="appointment",
            target_id=appointment.reference,
            metadata={"reason": reason, "nurse_id": str(appointment.assigned_nurse_id or "")},
        )
    notify(
        user=appointment.owner,
        kind=NotificationKind.APPOINTMENT_CANCELLED,
        title="Visit cancelled",
        body=(
            f"Visit {appointment.reference} on {appointment.scheduled_date:%d %b} was cancelled. "
            f"Reason: {reason}"
        ),
        link="/app/appointments",
    )
    if appointment.assigned_nurse_id:
        notify(
            user=appointment.assigned_nurse,
            kind=NotificationKind.APPOINTMENT_CANCELLED,
            title="Visit cancelled",
            body=f"Visit {appointment.reference} was cancelled by the office. Do not travel.",
            link="/app/nurse/visits",
        )
    queue_appointment_message(
        appointment,
        MessageKind.BOOKING_CANCELLED,
        reason=f"Reason: {reason}" if reason else "The office cancelled this visit.",
    )
    return appointment


def reschedule_appointment(
    *, appointment: Appointment, on_date: date, window: str, actor, request=None
) -> Appointment:
    with transaction.atomic():
        appointment = Appointment.objects.select_for_update().get(pk=appointment.pk)
        if appointment.status not in (AppointmentStatus.REQUESTED, AppointmentStatus.CONFIRMED):
            raise ConflictError(
                "Only an active appointment can be rescheduled.",
                code="appointment_not_reschedulable",
            )
        visit = Visit.objects.select_for_update().filter(appointment=appointment).first()
        if visit is not None and visit.status != VisitStatus.SCHEDULED:
            raise ConflictError(
                "The visit has already started. It cannot be moved.",
                code="visit_already_started",
            )
        if not valid_booking_date(on_date):
            raise BusinessError(
                "Choose a date within the booking window, Monday to Saturday.",
                code="invalid_date",
            )
        if appointment.assigned_nurse_id and not available_for(
            appointment.assigned_nurse, on_date, window
        ):
            raise ConflictError(
                "The assigned nurse is not available then. Reassign the visit after moving it.",
                code="nurse_not_available",
            )
        previous = {
            "scheduled_date": appointment.scheduled_date.isoformat(),
            "time_window": appointment.time_window,
        }
        appointment.scheduled_date = on_date
        appointment.time_window = window
        appointment.save(update_fields=["scheduled_date", "time_window", "updated_at"])
        audit_record(
            action="appointment.rescheduled",
            request=request,
            actor=actor,
            target_type="appointment",
            target_id=appointment.reference,
            metadata={"from": previous, "to": {"scheduled_date": on_date.isoformat(), "time_window": window}},
        )
    notify(
        user=appointment.owner,
        kind=NotificationKind.APPOINTMENT_RESCHEDULED,
        title="Visit moved",
        body=(
            f"Visit {appointment.reference} now takes place on "
            f"{on_date:%d %b %Y} ({WINDOW_BY_KEY[window]['label']})."
        ),
        link="/app/appointments",
    )
    if appointment.assigned_nurse_id:
        notify(
            user=appointment.assigned_nurse,
            kind=NotificationKind.APPOINTMENT_RESCHEDULED,
            title="Visit moved",
            body=(
                f"Visit {appointment.reference} moved to {on_date:%d %b %Y} "
                f"({WINDOW_BY_KEY[window]['label']})."
            ),
            link="/app/nurse/visits",
        )
    queue_appointment_message(appointment, MessageKind.BOOKING_RESCHEDULED)
    return appointment


# --------------------------------------------------------------------------- catalogue


def save_service(*, service: Service | None, data: dict, actor, request=None) -> Service:
    creating = service is None
    service = service or Service()
    for field in (
        "name",
        "category",
        "summary",
        "description",
        "duration_minutes",
        "price_kes",
        "preparation",
        "clinical_scope",
        "is_active",
        "sort_order",
    ):
        if field in data:
            setattr(service, field, data[field])
    if not service.slug:
        base = slugify(service.name)[:120] or "service"
        slug = base
        counter = 2
        while Service.objects.filter(slug=slug).exclude(pk=service.pk).exists():
            slug = f"{base}-{counter}"
            counter += 1
        service.slug = slug
    service.save()
    audit_record(
        action="service.created" if creating else "service.updated",
        request=request,
        actor=actor,
        target_type="service",
        target_id=str(service.pk),
        metadata={
            "name": service.name,
            "price_kes": str(service.price_kes),
            "is_active": service.is_active,
        },
    )
    return service


def save_service_area(
    *, area: ServiceArea | None, data: dict, actor, request=None
) -> ServiceArea:
    creating = area is None
    area = area or ServiceArea()
    for field in ("name", "sub_county", "delivery_fee_kes", "is_active", "notes"):
        if field in data:
            setattr(area, field, data[field])
    area.save()
    audit_record(
        action="service_area.created" if creating else "service_area.updated",
        request=request,
        actor=actor,
        target_type="service_area",
        target_id=str(area.pk),
        metadata={"name": area.name, "is_active": area.is_active},
    )
    return area


# --------------------------------------------------------------------------- complaints


def create_complaint(*, data: dict, actor, request=None) -> Complaint:
    raised_by = data.get("raised_by")
    complaint = Complaint.objects.create(
        reference=_reference("CMP", Complaint),
        raised_by=raised_by,
        raised_by_name=data["raised_by_name"],
        raised_by_email=data.get("raised_by_email", ""),
        raised_by_phone=data.get("raised_by_phone", ""),
        appointment=data.get("appointment"),
        category=data["category"],
        subject=data["subject"],
        details=data["details"],
        assigned_to=actor,
    )
    audit_record(
        action="complaint.logged",
        request=request,
        actor=actor,
        target_type="complaint",
        target_id=complaint.reference,
        metadata={"category": complaint.category, "subject": complaint.subject},
    )
    return complaint


def update_complaint(
    *, complaint: Complaint, status: str, note: str, actor, request=None
) -> Complaint:
    if status not in ComplaintStatus.values:
        raise BusinessError("Choose a valid complaint status.", code="invalid_status")
    if status in (ComplaintStatus.RESOLVED, ComplaintStatus.DISMISSED) and not note.strip():
        raise BusinessError(
            "Record what was decided before closing this complaint.",
            code="resolution_note_required",
        )
    with transaction.atomic():
        complaint = Complaint.objects.select_for_update().get(pk=complaint.pk)
        previous = complaint.status
        complaint.status = status
        if note:
            complaint.resolution_note = note
        complaint.resolved_at = (
            timezone.now()
            if status in (ComplaintStatus.RESOLVED, ComplaintStatus.DISMISSED)
            else None
        )
        complaint.assigned_to = complaint.assigned_to or actor
        complaint.save(
            update_fields=[
                "status",
                "resolution_note",
                "resolved_at",
                "assigned_to",
                "updated_at",
            ]
        )
        audit_record(
            action="complaint.status_updated",
            request=request,
            actor=actor,
            target_type="complaint",
            target_id=complaint.reference,
            metadata={"from": previous, "to": status},
        )
    if complaint.raised_by is not None:
        notify(
            user=complaint.raised_by,
            kind=NotificationKind.COMPLAINT_UPDATE,
            title=f"Complaint {complaint.get_status_display().lower()}",
            body=f"Your complaint {complaint.reference} is now {complaint.get_status_display().lower()}.",
            link="/app/notifications",
        )
    return complaint


# --------------------------------------------------------------------------- payments


def record_payment(*, data: dict, actor, request=None) -> Payment:
    appointment = data["appointment"]
    if appointment.status == AppointmentStatus.CANCELLED_BY_PATIENT or (
        appointment.status == AppointmentStatus.CANCELLED_BY_BUSINESS
    ):
        raise ConflictError(
            "A cancelled appointment should not receive a payment.",
            code="appointment_cancelled",
        )
    payment = Payment.objects.create(
        reference=_reference("PAY", Payment),
        appointment=appointment,
        amount_kes=data["amount_kes"],
        method=data["method"],
        receipt_number=data.get("receipt_number", ""),
        received_on=data.get("received_on") or timezone.localdate(),
        recorded_by=actor,
    )
    audit_record(
        action="payment.recorded",
        request=request,
        actor=actor,
        target_type="payment",
        target_id=payment.reference,
        metadata={
            "appointment": appointment.reference,
            "amount_kes": str(payment.amount_kes),
            "method": payment.method,
        },
    )
    notify(
        user=appointment.owner,
        kind=NotificationKind.PAYMENT_UPDATE,
        title="Payment recorded",
        body=(
            f"We recorded KES {payment.amount_kes:,.2f} for visit {appointment.reference}. "
            f"Receipt {payment.reference}."
        ),
        link="/app/payments",
    )
    return payment


def refund_payment(
    *, payment: Payment, amount: Decimal, reason: str, actor, request=None, via_provider: bool = False
) -> Payment:
    with transaction.atomic():
        payment = Payment.objects.select_for_update().get(pk=payment.pk)
        if payment.method == PaymentMethod.PESACORE and not via_provider:
            raise ConflictError(
                "M-Pesa payments are refunded on the gateway transactions list.",
                code="gateway_refund_required",
            )
        if payment.status == PaymentStatus.REFUNDED:
            raise ConflictError("This payment is already fully refunded.", code="already_refunded")
        remaining = payment.amount_kes - payment.refunded_amount_kes
        if amount <= 0 or amount > remaining:
            raise BusinessError(
                f"Refund between KES 1 and KES {remaining:.2f}.", code="invalid_refund_amount"
            )
        payment.refunded_amount_kes += amount
        payment.refund_reason = reason
        payment.refunded_at = timezone.now()
        payment.status = (
            PaymentStatus.REFUNDED
            if payment.refunded_amount_kes >= payment.amount_kes
            else PaymentStatus.PARTIALLY_REFUNDED
        )
        payment.save(
            update_fields=[
                "refunded_amount_kes",
                "refund_reason",
                "refunded_at",
                "status",
                "updated_at",
            ]
        )
        audit_record(
            action="payment.refunded",
            request=request,
            actor=actor,
            target_type="payment",
            target_id=payment.reference,
            metadata={
                "amount_kes": str(amount),
                "reason": reason,
                "status": payment.status,
                "via_provider": via_provider,
            },
        )
    return payment
