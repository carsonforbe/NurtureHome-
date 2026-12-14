from django.conf import settings
from django.db import models

from apps.core.models import UUIDModel

from .constants import TIME_WINDOW_CHOICES


class AppointmentStatus(models.TextChoices):
    REQUESTED = "requested", "Requested"
    CONFIRMED = "confirmed", "Confirmed"
    CANCELLED_BY_PATIENT = "cancelled_by_patient", "Cancelled by patient"
    CANCELLED_BY_BUSINESS = "cancelled_by_business", "Cancelled by Nurture Homecare"
    COMPLETED = "completed", "Completed"
    MISSED = "missed", "Visit not completed"


class Appointment(UUIDModel):
    """A home visit request. Pricing and address details are snapshotted at booking time."""

    reference = models.CharField(max_length=24, unique=True)
    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="appointments"
    )
    recipient = models.ForeignKey(
        "patients.CareRecipient", on_delete=models.PROTECT, related_name="appointments"
    )
    service = models.ForeignKey(
        "catalogue.Service", on_delete=models.PROTECT, related_name="appointments"
    )
    service_name = models.CharField(max_length=120)
    service_slug = models.SlugField(max_length=140)
    duration_minutes = models.PositiveSmallIntegerField()
    area = models.ForeignKey(
        "catalogue.ServiceArea", on_delete=models.PROTECT, related_name="appointments"
    )
    area_name = models.CharField(max_length=80)
    address_line1 = models.CharField(max_length=200)
    address_line2 = models.CharField(max_length=200, blank=True)
    address_instructions = models.CharField(max_length=300, blank=True)
    latitude = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    longitude = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    contact_phone = models.CharField(max_length=20)
    scheduled_date = models.DateField(db_index=True)
    time_window = models.CharField(max_length=20, choices=TIME_WINDOW_CHOICES)
    status = models.CharField(
        max_length=32, choices=AppointmentStatus.choices, default=AppointmentStatus.REQUESTED
    )
    price_kes = models.DecimalField(max_digits=10, decimal_places=2)
    delivery_fee_kes = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    total_kes = models.DecimalField(max_digits=10, decimal_places=2)
    patient_notes = models.TextField(blank=True, max_length=1000)
    consent_confirmed_at = models.DateTimeField()
    consent_version = models.CharField(max_length=20)
    cancellation_reason = models.CharField(max_length=300, blank=True)
    cancelled_at = models.DateTimeField(null=True, blank=True)
    assigned_nurse = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="assigned_appointments",
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-scheduled_date", "-created_at"]
        indexes = [
            models.Index(fields=["owner", "scheduled_date"]),
            models.Index(fields=["scheduled_date", "time_window", "status"]),
            models.Index(fields=["assigned_nurse", "scheduled_date"]),
        ]

    def __str__(self) -> str:
        return f"{self.reference} · {self.service_name} · {self.scheduled_date}"

    @property
    def is_active(self) -> bool:
        return self.status in (AppointmentStatus.REQUESTED, AppointmentStatus.CONFIRMED)
