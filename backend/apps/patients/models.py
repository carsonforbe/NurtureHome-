from django.conf import settings
from django.db import models
from django.db.models import Q

from apps.core.models import UUIDModel


class PatientProfile(UUIDModel):
    """Non-clinical account holder details. Clinical records are separate and consent-gated."""

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="patient_profile"
    )
    date_of_birth = models.DateField(null=True, blank=True)
    preferred_language = models.CharField(max_length=40, default="English")
    emergency_contact_name = models.CharField(max_length=120, blank=True)
    emergency_contact_phone = models.CharField(max_length=20, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self) -> str:
        return f"Patient profile for {self.user.email}"


class Relationship(models.TextChoices):
    SELF = "self", "Myself"
    SPOUSE = "spouse", "Spouse or partner"
    PARENT = "parent", "Parent"
    CHILD = "child", "Child"
    SIBLING = "sibling", "Sibling"
    GUARDIAN = "guardian", "Legal guardian"
    OTHER = "other", "Other authorised person"


class CareRecipient(UUIDModel):
    """Someone the account holder can request care for, with an explicit authorisation record."""

    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="care_recipients"
    )
    full_name = models.CharField(max_length=120)
    relationship = models.CharField(max_length=20, choices=Relationship.choices)
    date_of_birth = models.DateField(null=True, blank=True)
    phone = models.CharField(max_length=20, blank=True)
    is_self = models.BooleanField(default=False)
    authorisation_note = models.CharField(
        max_length=300,
        blank=True,
        help_text="How the account holder is authorised to arrange care for this person.",
    )
    authorisation_confirmed_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-is_self", "full_name"]
        constraints = [
            models.UniqueConstraint(
                fields=["owner"],
                condition=Q(is_self=True),
                name="one_self_recipient_per_owner",
            )
        ]

    def __str__(self) -> str:
        return f"{self.full_name} ({self.get_relationship_display()})"


def ensure_patient_profile(user):
    """Create the profile and the self care recipient for a patient account."""
    if user.role != "patient":
        return None, None
    profile, _ = PatientProfile.objects.get_or_create(user=user)
    recipient, _ = CareRecipient.objects.get_or_create(
        owner=user,
        is_self=True,
        defaults={
            "full_name": user.full_name,
            "relationship": Relationship.SELF,
            "phone": user.phone,
        },
    )
    return profile, recipient
