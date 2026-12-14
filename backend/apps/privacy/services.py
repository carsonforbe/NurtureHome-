"""Create and answer data-subject requests."""
import secrets

from django.db import transaction
from django.utils import timezone

from apps.audit.services import record as audit_record
from apps.core.api_errors import BusinessError, ConflictError

from .models import DataSubjectRequest, RequestStatus, RequestType


def _reference() -> str:
    stamp = timezone.localdate().strftime("%y%m%d")
    for _attempt in range(20):
        candidate = f"DSR-{stamp}-{secrets.token_hex(2).upper()}"
        if not DataSubjectRequest.objects.filter(reference=candidate).exists():
            return candidate
    raise BusinessError("Could not create a request reference.", code="reference_failed")


def create_request(*, user, request_type: str, details: str, request=None) -> DataSubjectRequest:
    if request_type not in RequestType.values:
        raise BusinessError("Choose a valid request type.", code="invalid_request_type")
    open_request = DataSubjectRequest.objects.filter(
        user=user, status__in=[RequestStatus.RECEIVED, RequestStatus.IN_PROGRESS]
    ).first()
    if open_request is not None:
        raise ConflictError(
            f"Request {open_request.reference} is still open. We will answer that one first.",
            code="request_already_open",
        )
    row = DataSubjectRequest.objects.create(
        reference=_reference(),
        user=user,
        request_type=request_type,
        details=details.strip(),
    )
    audit_record(
        action="privacy.request_created",
        request=request,
        actor=user,
        target_type="data_subject_request",
        target_id=row.reference,
        metadata={"type": request_type},
    )
    return row


def answer_request(
    *, row: DataSubjectRequest, status: str, note: str, actor, request=None
) -> DataSubjectRequest:
    if status not in RequestStatus.values:
        raise BusinessError("Choose a valid request status.", code="invalid_status")
    if status in (RequestStatus.COMPLETED, RequestStatus.REFUSED) and not note.strip():
        raise BusinessError(
            "Record what was done or why the request is refused.",
            code="outcome_note_required",
        )
    with transaction.atomic():
        row = DataSubjectRequest.objects.select_for_update().get(pk=row.pk)
        previous = row.status
        row.status = status
        row.handled_by = actor
        if note.strip():
            row.outcome_note = note.strip()[:1000]
        row.completed_at = (
            timezone.now()
            if status in (RequestStatus.COMPLETED, RequestStatus.REFUSED)
            else None
        )
        row.save(
            update_fields=["status", "handled_by", "outcome_note", "completed_at"]
        )
        audit_record(
            action="privacy.request_answered",
            request=request,
            actor=actor,
            target_type="data_subject_request",
            target_id=row.reference,
            metadata={"from": previous, "to": status},
        )
    return row
