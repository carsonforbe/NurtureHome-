from django.conf import settings
from django.db import models

from apps.core.models import UUIDModel


class VisitStatus(models.TextChoices):
    SCHEDULED = "scheduled", "Scheduled"
    EN_ROUTE = "en_route", "Nurse on the way"
    IN_PROGRESS = "in_progress", "Visit in progress"
    COMPLETED = "completed", "Visit completed"
    MISSED = "missed", "Visit not completed"


class Visit(UUIDModel):
    """Clinical visit record created when a requested appointment is assigned."""

    appointment = models.OneToOneField(
        "bookings.Appointment", on_delete=models.PROTECT, related_name="visit"
    )
    nurse = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="visits"
    )
    status = models.CharField(
        max_length=20, choices=VisitStatus.choices, default=VisitStatus.SCHEDULED
    )
    started_at = models.DateTimeField(null=True, blank=True)
    completed_at = models.DateTimeField(null=True, blank=True)
    patient_present = models.BooleanField(null=True, blank=True)
    summary = models.TextField(blank=True, max_length=4000)
    missed_reason = models.CharField(max_length=300, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-appointment__scheduled_date", "-created_at"]
        indexes = [
            models.Index(fields=["nurse", "status"]),
            models.Index(fields=["status", "created_at"]),
        ]

    def __str__(self) -> str:
        return f"{self.appointment.reference} · {self.get_status_display()}"

    @property
    def is_finished(self) -> bool:
        return self.status in (VisitStatus.COMPLETED, VisitStatus.MISSED)


class ObservationKind(models.TextChoices):
    TEMPERATURE = "temperature", "Temperature"
    PULSE = "pulse", "Pulse"
    RESPIRATION = "respiration", "Respiratory rate"
    OXYGEN_SATURATION = "oxygen_saturation", "Oxygen saturation"
    SYSTOLIC_BP = "systolic_bp", "Systolic blood pressure"
    DIASTOLIC_BP = "diastolic_bp", "Diastolic blood pressure"
    BLOOD_GLUCOSE = "blood_glucose", "Blood glucose"
    WEIGHT = "weight", "Weight"
    NOTE = "note", "Clinical note"


OBSERVATION_UNITS = {
    ObservationKind.TEMPERATURE: "°C",
    ObservationKind.PULSE: "bpm",
    ObservationKind.RESPIRATION: "/min",
    ObservationKind.OXYGEN_SATURATION: "%",
    ObservationKind.SYSTOLIC_BP: "mmHg",
    ObservationKind.DIASTOLIC_BP: "mmHg",
    ObservationKind.BLOOD_GLUCOSE: "mmol/L",
    ObservationKind.WEIGHT: "kg",
    ObservationKind.NOTE: "",
}


class Observation(UUIDModel):
    """An observation recorded during the visit. Records cannot be deleted through the API."""

    visit = models.ForeignKey(Visit, on_delete=models.CASCADE, related_name="observations")
    recorded_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="observations"
    )
    kind = models.CharField(max_length=32, choices=ObservationKind.choices)
    value = models.DecimalField(max_digits=6, decimal_places=2, null=True, blank=True)
    unit = models.CharField(max_length=12, blank=True)
    notes = models.TextField(blank=True, max_length=1000)
    recorded_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-recorded_at"]
        indexes = [models.Index(fields=["visit", "kind"])]

    def __str__(self) -> str:
        return f"{self.get_kind_display()}: {self.value or self.notes[:40]}"


class ConsentKind(models.TextChoices):
    TREATMENT = "treatment", "Consent to care"
    DATA_SHARING = "data_sharing", "Consent to share records"


class ConsentMethod(models.TextChoices):
    VERBAL = "verbal", "Verbal"
    WRITTEN = "written", "Written"


class VisitConsent(UUIDModel):
    visit = models.ForeignKey(Visit, on_delete=models.CASCADE, related_name="consents")
    kind = models.CharField(max_length=20, choices=ConsentKind.choices)
    granted = models.BooleanField(default=True)
    method = models.CharField(max_length=12, choices=ConsentMethod.choices)
    granted_by_name = models.CharField(max_length=120)
    relationship = models.CharField(max_length=60, blank=True)
    note = models.CharField(max_length=500, blank=True)
    captured_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="captured_consents"
    )
    captured_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["captured_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["visit", "kind"], name="one_consent_record_per_visit_kind"
            )
        ]

    def __str__(self) -> str:
        return f"{self.get_kind_display()} · {'granted' if self.granted else 'refused'}"
