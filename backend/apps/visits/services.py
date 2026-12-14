"""Clinical visit rules. Completion requires a clear record and valid consent."""
from django.db import transaction
from django.utils import timezone

from apps.audit.services import record as audit_record
from apps.bookings.models import AppointmentStatus
from apps.core.api_errors import BusinessError, ConflictError
from apps.visits.models import ConsentKind, VisitConsent, VisitStatus

ALLOWED_TRANSITIONS = {
    VisitStatus.SCHEDULED: {VisitStatus.EN_ROUTE, VisitStatus.IN_PROGRESS, VisitStatus.MISSED},
    VisitStatus.EN_ROUTE: {VisitStatus.IN_PROGRESS, VisitStatus.MISSED},
    VisitStatus.IN_PROGRESS: {VisitStatus.COMPLETED, VisitStatus.MISSED},
    VisitStatus.COMPLETED: set(),
    VisitStatus.MISSED: set(),
}


def update_visit_status(
    *,
    visit,
    status: str,
    actor,
    request=None,
    summary: str | None = None,
    patient_present: bool | None = None,
    missed_reason: str = "",
):
    with transaction.atomic():
        from .models import Visit

        visit = Visit.objects.select_for_update().select_related("appointment").get(pk=visit.pk)
        if visit.is_finished:
            raise ConflictError("This visit is closed and cannot be changed.", code="visit_closed")
        if status not in ALLOWED_TRANSITIONS[visit.status]:
            raise ConflictError(
                f"Change the visit from {visit.get_status_display()} to a valid next step.",
                code="invalid_visit_transition",
            )
        if summary is not None:
            summary = summary.strip()
            if len(summary) > 4000:
                raise BusinessError("The visit summary is too long.", code="summary_too_long")
            visit.summary = summary
        if patient_present is not None:
            visit.patient_present = patient_present

        if status == VisitStatus.MISSED:
            reason = missed_reason.strip()
            if len(reason) < 5:
                raise BusinessError(
                    "Give a short reason why the visit was not completed.",
                    code="missed_reason_required",
                )
            visit.missed_reason = reason[:300]
            visit.completed_at = timezone.now()
            visit.appointment.status = AppointmentStatus.MISSED
        elif status == VisitStatus.COMPLETED:
            if visit.patient_present is not True:
                raise BusinessError(
                    "Confirm that the patient was present before completing the visit.",
                    code="patient_presence_required",
                )
            if len(visit.summary.strip()) < 20:
                raise BusinessError(
                    "Add a visit summary of at least 20 characters before completing.",
                    code="summary_required",
                )
            consent = VisitConsent.objects.filter(
                visit=visit, kind=ConsentKind.TREATMENT, granted=True
            ).exists()
            if not consent:
                raise BusinessError(
                    "Record the patient's consent to care before completing the visit.",
                    code="treatment_consent_required",
                    status_code=409,
                )
            visit.completed_at = timezone.now()
            visit.appointment.status = AppointmentStatus.COMPLETED
        elif status == VisitStatus.IN_PROGRESS and visit.started_at is None:
            visit.started_at = timezone.now()

        visit.status = status
        visit.save()
        visit.appointment.save(update_fields=["status", "updated_at"])
        audit_record(
            action="visit.status_updated",
            request=request,
            actor=actor,
            target_type="visit",
            target_id=str(visit.pk),
            metadata={"reference": visit.appointment.reference, "status": status},
        )
        return visit
