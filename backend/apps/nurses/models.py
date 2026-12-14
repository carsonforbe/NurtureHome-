from django.conf import settings
from django.db import models
from django.db.models import Q
from django.utils import timezone

from apps.accounts.models import UserRole
from apps.core.models import UUIDModel


class CredentialKind(models.TextChoices):
    NURSING_LICENSE = "nursing_license", "Nursing council licence"
    NATIONAL_ID = "national_id", "National identity document"
    POLICE_CLEARANCE = "police_clearance", "Police clearance"
    PROFESSIONAL_INDEMNITY = "professional_indemnity", "Professional indemnity"
    OTHER = "other", "Other credential"


class CredentialStatus(models.TextChoices):
    PENDING = "pending", "Pending review"
    VERIFIED = "verified", "Verified"
    REJECTED = "rejected", "Rejected"


class NurseProfile(UUIDModel):
    """Professional profile for a nurse account. Verification is an administrator action."""

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="nurse_profile",
        limit_choices_to={"role": UserRole.NURSE},
    )
    registration_number = models.CharField(max_length=64, blank=True)
    license_expiry = models.DateField(null=True, blank=True)
    qualifications = models.TextField(blank=True, max_length=2000)
    specialities = models.CharField(
        max_length=240,
        blank=True,
        help_text="Comma-separated, for example: wound care, maternal health.",
    )
    services = models.ManyToManyField(
        "catalogue.Service", blank=True, related_name="nurse_profiles"
    )
    years_experience = models.PositiveSmallIntegerField(null=True, blank=True)
    bio = models.TextField(blank=True, max_length=1000)
    is_accepting_visits = models.BooleanField(default=False)
    verified_at = models.DateTimeField(null=True, blank=True)
    verified_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="nurse_verifications",
    )
    verification_note = models.CharField(max_length=500, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["user__full_name"]

    def __str__(self) -> str:
        return f"{self.user.full_name} · {self.registration_number or 'unregistered'}"

    @property
    def verified(self) -> bool:
        return self.verified_at is not None

    @property
    def current_license(self):
        return (
            self.credentials.filter(kind=CredentialKind.NURSING_LICENSE)
            .filter(Q(status=CredentialStatus.VERIFIED))
            .filter(Q(expires_on__isnull=True) | Q(expires_on__gte=timezone.localdate()))
            .order_by("-expires_on")
            .first()
        )

    @property
    def assignability_reason(self) -> str:
        """A short, human-readable reason when a nurse cannot take a visit."""
        if not self.user.is_active:
            return "The account is inactive."
        if self.user.role != UserRole.NURSE:
            return "The account is not a nurse account."
        if not self.user.mfa_enabled:
            return "A second factor is not enrolled."
        if not self.verified:
            return "The nurse profile is not verified."
        if not self.is_accepting_visits:
            return "The nurse is not accepting new visits."
        if self.current_license is None:
            return "No current verified nursing licence."
        return ""

    @property
    def is_assignable(self) -> bool:
        return not self.assignability_reason


class NurseCredential(UUIDModel):
    profile = models.ForeignKey(
        NurseProfile, on_delete=models.CASCADE, related_name="credentials"
    )
    kind = models.CharField(max_length=32, choices=CredentialKind.choices)
    title = models.CharField(max_length=120)
    reference_number = models.CharField(max_length=80)
    issuer = models.CharField(max_length=120, blank=True)
    issued_on = models.DateField(null=True, blank=True)
    expires_on = models.DateField(null=True, blank=True)
    status = models.CharField(
        max_length=16, choices=CredentialStatus.choices, default=CredentialStatus.PENDING
    )
    verified_at = models.DateTimeField(null=True, blank=True)
    verified_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="credential_verifications",
    )
    review_note = models.CharField(max_length=500, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [models.Index(fields=["profile", "kind", "status"])]

    def __str__(self) -> str:
        return f"{self.get_kind_display()} · {self.title}"

    @property
    def is_current(self) -> bool:
        if self.status != CredentialStatus.VERIFIED:
            return False
        return self.expires_on is None or self.expires_on >= timezone.localdate()


class NurseDocument(UUIDModel):
    """An encrypted credential file. The bytes live under MEDIA_ROOT, never in the database."""

    profile = models.ForeignKey(
        NurseProfile, on_delete=models.CASCADE, related_name="documents"
    )
    credential = models.ForeignKey(
        NurseCredential,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="documents",
    )
    original_name = models.CharField(max_length=200)
    content_type = models.CharField(max_length=40)
    size_bytes = models.PositiveIntegerField()
    sha256 = models.CharField(max_length=64)
    storage_name = models.CharField(max_length=120, unique=True)
    uploaded_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-uploaded_at"]
        indexes = [models.Index(fields=["profile", "uploaded_at"])]

    def __str__(self) -> str:
        return f"{self.original_name} for {self.profile_id}"


class NurseAvailability(UUIDModel):
    profile = models.ForeignKey(
        NurseProfile, on_delete=models.CASCADE, related_name="availability"
    )
    weekday = models.PositiveSmallIntegerField(
        help_text="0 is Monday. 6 is Sunday."
    )
    start_time = models.TimeField()
    end_time = models.TimeField()

    class Meta:
        ordering = ["weekday", "start_time"]
        constraints = [
            models.UniqueConstraint(
                fields=["profile", "weekday", "start_time", "end_time"],
                name="unique_nurse_availability_slot",
            )
        ]

    def __str__(self) -> str:
        return f"{self.get_weekday_display() if hasattr(self, 'get_weekday_display') else self.weekday} {self.start_time}–{self.end_time}"


class NurseTimeOff(UUIDModel):
    profile = models.ForeignKey(
        NurseProfile, on_delete=models.CASCADE, related_name="time_off"
    )
    start_date = models.DateField()
    end_date = models.DateField()
    reason = models.CharField(max_length=200, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-start_date", "-end_date"]
        indexes = [models.Index(fields=["profile", "start_date", "end_date"])]

    def __str__(self) -> str:
        return f"Time off {self.start_date} to {self.end_date}"
