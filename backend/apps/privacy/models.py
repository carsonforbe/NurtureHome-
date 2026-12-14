"""Data-subject requests under the Data Protection Act, 2019.

A request is a record of a duty, not an automatic deletion. Clinical and financial records
must be kept for their legal period, so an erasure request is reviewed by a person and answered
in writing. Every step is audited.
"""
from datetime import timedelta

from django.conf import settings
from django.db import models
from django.utils import timezone

from apps.core.models import UUIDModel

RESPONSE_DAYS = 30


class RequestType(models.TextChoices):
    EXPORT = "export", "Copy of my data"
    CORRECTION = "correction", "Correct my data"
    ERASURE = "erasure", "Delete my data"


class RequestStatus(models.TextChoices):
    RECEIVED = "received", "Received"
    IN_PROGRESS = "in_progress", "In progress"
    COMPLETED = "completed", "Completed"
    REFUSED = "refused", "Refused"


class DataSubjectRequest(UUIDModel):
    reference = models.CharField(max_length=24, unique=True)
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="data_requests"
    )
    request_type = models.CharField(max_length=16, choices=RequestType.choices)
    details = models.TextField(max_length=2000, blank=True)
    status = models.CharField(
        max_length=16, choices=RequestStatus.choices, default=RequestStatus.RECEIVED
    )
    received_at = models.DateTimeField(auto_now_add=True)
    due_at = models.DateTimeField()
    completed_at = models.DateTimeField(null=True, blank=True)
    outcome_note = models.CharField(max_length=1000, blank=True)
    handled_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="data_requests_handled",
    )

    class Meta:
        ordering = ["-received_at"]
        indexes = [
            models.Index(fields=["status", "due_at"]),
            models.Index(fields=["user", "received_at"]),
        ]

    def __str__(self) -> str:
        return f"{self.reference} · {self.get_request_type_display()} · {self.status}"

    @property
    def is_open(self) -> bool:
        return self.status in (RequestStatus.RECEIVED, RequestStatus.IN_PROGRESS)

    @property
    def is_overdue(self) -> bool:
        return self.is_open and self.due_at < timezone.now()

    def save(self, *args, **kwargs):
        if not self.due_at:
            self.due_at = timezone.now() + timedelta(days=RESPONSE_DAYS)
        super().save(*args, **kwargs)
