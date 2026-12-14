"""In-app notifications.

A notification is a short, non-clinical message for one account. It never carries
diagnoses, observations or other clinical detail, because it may appear on a shared
device. Email and SMS delivery are a later milestone; this table is the in-app channel.
"""
from django.conf import settings
from django.db import models
from django.utils import timezone

from apps.core.models import UUIDModel


class NotificationKind(models.TextChoices):
    APPOINTMENT_REQUESTED = "appointment_requested", "Visit requested"
    APPOINTMENT_CONFIRMED = "appointment_confirmed", "Visit confirmed"
    APPOINTMENT_CANCELLED = "appointment_cancelled", "Visit cancelled"
    APPOINTMENT_RESCHEDULED = "appointment_rescheduled", "Visit moved"
    NURSE_ASSIGNED = "nurse_assigned", "Nurse assigned"
    PAYMENT_UPDATE = "payment_update", "Payment update"
    COMPLAINT_UPDATE = "complaint_update", "Complaint update"
    CREDENTIAL_UPDATE = "credential_update", "Credential update"
    ACCOUNT_UPDATE = "account_update", "Account update"


class Notification(UUIDModel):
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="notifications"
    )
    kind = models.CharField(max_length=32, choices=NotificationKind.choices)
    title = models.CharField(max_length=140)
    body = models.CharField(max_length=500)
    link = models.CharField(max_length=200, blank=True)
    read_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["user", "read_at", "created_at"]),
            models.Index(fields=["user", "created_at"]),
        ]

    def __str__(self) -> str:
        return f"{self.kind} for {self.user_id}"

    @property
    def is_read(self) -> bool:
        return self.read_at is not None

    def mark_read(self) -> None:
        if self.read_at is None:
            self.read_at = timezone.now()
            self.save(update_fields=["read_at"])


class NotificationPreference(UUIDModel):
    """Per-account choices for the delivery channels. In-app is always on.

    These are service messages about care the person requested, not marketing. A person may
    still turn email or SMS off and read everything in the portal.
    """

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="notification_preference"
    )
    email_enabled = models.BooleanField(default=True)
    sms_enabled = models.BooleanField(default=True)
    visit_reminders = models.BooleanField(default=True)
    appointment_updates = models.BooleanField(default=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self) -> str:
        return f"Notification preferences for {self.user_id}"

    @classmethod
    def for_user(cls, user):
        preference, _ = cls.objects.get_or_create(user=user)
        return preference
