"""Email and SMS outbox.

Every message is rendered on the server from an approved, non-clinical template and stored
before delivery. A delivery attempt is written down whether it succeeds, is skipped because a
gateway is not configured, or fails and will be retried. Clinical detail is never placed in
these rows: only booking facts that the family already sees in the portal.
"""
from django.conf import settings
from django.db import models

from apps.core.models import UUIDModel


class MessageChannel(models.TextChoices):
    EMAIL = "email", "Email"
    SMS = "sms", "SMS"


class MessageKind(models.TextChoices):
    BOOKING_RECEIVED = "booking_received", "Visit request received"
    BOOKING_CONFIRMED = "booking_confirmed", "Visit confirmed"
    BOOKING_RESCHEDULED = "booking_rescheduled", "Visit moved"
    BOOKING_CANCELLED = "booking_cancelled", "Visit cancelled"
    VISIT_REMINDER = "visit_reminder", "Visit reminder"
    NURSE_ASSIGNED = "nurse_assigned", "Nurse assignment notice"


class DeliveryStatus(models.TextChoices):
    QUEUED = "queued", "Queued"
    SENT = "sent", "Sent"
    FAILED = "failed", "Failed"
    SKIPPED = "skipped", "Skipped"
    SUPPRESSED = "suppressed", "Not sent by preference"


class MessageTemplate(UUIDModel):
    """One editable text for one kind on one channel. Administrators may change the words."""

    key = models.CharField(max_length=48, choices=MessageKind.choices)
    channel = models.CharField(max_length=8, choices=MessageChannel.choices)
    subject = models.CharField(
        max_length=200, blank=True, help_text="Email only. Ignored for SMS."
    )
    body = models.TextField(help_text="Plain text with {{ placeholders }} from the approved list.")
    is_active = models.BooleanField(default=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["key", "channel"]
        constraints = [
            models.UniqueConstraint(fields=["key", "channel"], name="one_template_per_kind_channel")
        ]

    def __str__(self) -> str:
        return f"{self.get_key_display()} · {self.get_channel_display()}"


class OutboundMessage(UUIDModel):
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="outbound_messages",
    )
    appointment = models.ForeignKey(
        "bookings.Appointment",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="outbound_messages",
    )
    channel = models.CharField(max_length=8, choices=MessageChannel.choices)
    kind = models.CharField(max_length=48, choices=MessageKind.choices)
    to_address = models.CharField(max_length=254)
    subject = models.CharField(max_length=200, blank=True)
    body = models.TextField()
    status = models.CharField(
        max_length=12, choices=DeliveryStatus.choices, default=DeliveryStatus.QUEUED
    )
    attempts = models.PositiveSmallIntegerField(default=0)
    last_error = models.CharField(max_length=500, blank=True)
    provider = models.CharField(max_length=32, blank=True)
    provider_reference = models.CharField(max_length=120, blank=True)
    dedupe_key = models.CharField(max_length=160, unique=True, null=True, blank=True)
    next_attempt_at = models.DateTimeField(null=True, blank=True)
    queued_at = models.DateTimeField(auto_now_add=True)
    sent_at = models.DateTimeField(null=True, blank=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-queued_at"]
        indexes = [
            models.Index(fields=["status", "next_attempt_at"]),
            models.Index(fields=["channel", "status"]),
        ]
        verbose_name = "outbound message"
        verbose_name_plural = "outbound messages"

    def __str__(self) -> str:
        return f"{self.channel} {self.kind} to {self.to_address} ({self.status})"

    @property
    def is_retryable(self) -> bool:
        """Suppressed rows are never retried: the account holder turned the channel off."""
        return self.status in (DeliveryStatus.FAILED, DeliveryStatus.SKIPPED)
