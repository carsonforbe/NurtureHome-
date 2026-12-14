"""Append-only audit trail. Records can be created and read, never changed."""
from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models

from apps.core.models import UUIDModel


class ImmutableAuditQuerySet(models.QuerySet):
    def update(self, **kwargs):
        raise ValidationError("Audit records are immutable.")

    def delete(self):
        raise ValidationError("Audit records cannot be deleted.")


class AuditEvent(UUIDModel):
    actor = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="audit_events",
    )
    actor_email = models.CharField(max_length=254, blank=True)
    actor_role = models.CharField(max_length=20, blank=True)
    action = models.CharField(max_length=64, db_index=True)
    target_type = models.CharField(max_length=64, blank=True)
    target_id = models.CharField(max_length=64, blank=True)
    request_id = models.CharField(max_length=64, blank=True)
    ip_address = models.GenericIPAddressField(null=True, blank=True)
    user_agent = models.CharField(max_length=300, blank=True)
    metadata = models.JSONField(default=dict, blank=True)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)

    objects = ImmutableAuditQuerySet.as_manager()

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["actor_email", "created_at"]),
            models.Index(fields=["action", "created_at"]),
        ]

    def __str__(self) -> str:
        return f"{self.created_at:%Y-%m-%d %H:%M} {self.action} {self.actor_email}"

    def save(self, *args, **kwargs):
        if not self._state.adding:
            raise ValidationError("Audit records are immutable.")
        return super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise ValidationError("Audit records cannot be deleted.")


class AuditAction(models.TextChoices):
    REGISTERED = "auth.registered", "Account registered"
    LOGIN_SUCCEEDED = "auth.login_succeeded", "Sign-in succeeded"
    LOGIN_FAILED = "auth.login_failed", "Sign-in failed"
    LOCKED_OUT = "auth.locked_out", "Sign-in locked"
    MFA_REQUIRED = "auth.mfa_required", "Second factor required"
    MFA_SETUP_STARTED = "auth.mfa_setup_started", "Second factor enrolment started"
    MFA_VERIFIED = "auth.mfa_verified", "Second factor verified"
    MFA_FAILED = "auth.mfa_failed", "Second factor failed"
    MFA_ENABLED = "auth.mfa_enabled", "Second factor enabled"
    MFA_DISABLED = "auth.mfa_disabled", "Second factor disabled"
    MFA_RECOVERY_ROTATED = "auth.mfa_recovery_rotated", "Recovery codes rotated"
    EMAIL_VERIFICATION_SENT = "auth.email_verification_sent", "Email confirmation sent"
    EMAIL_VERIFIED = "auth.email_verified", "Email confirmed"
    LOGGED_OUT = "auth.logged_out", "Signed out"
    REFRESHED = "auth.token_refreshed", "Access token refreshed"
    SESSION_REVOKED = "auth.session_revoked", "Session revoked"
    SESSIONS_REVOKED_ALL = "auth.sessions_revoked_all", "All sessions revoked"
    PASSWORD_CHANGED = "auth.password_changed", "Password changed"
    PASSWORD_RESET_REQUESTED = "auth.password_reset_requested", "Password reset requested"
    PASSWORD_RESET_COMPLETED = "auth.password_reset_completed", "Password reset completed"
    PROFILE_UPDATED = "auth.profile_updated", "Profile updated"
    NURSE_PROFILE_UPDATED = "nurse.profile_updated", "Nurse profile updated"
    CREDENTIAL_SUBMITTED = "nurse.credential_submitted", "Credential submitted"
    AVAILABILITY_UPDATED = "nurse.availability_updated", "Availability updated"
    TIME_OFF_ADDED = "nurse.time_off_added", "Time off added"
    VISIT_ASSIGNED = "visit.assigned", "Visit assigned"
    VISIT_STATUS_UPDATED = "visit.status_updated", "Visit status updated"
    OBSERVATIONS_RECORDED = "visit.observations_recorded", "Observations recorded"
    CONSENT_RECORDED = "visit.consent_recorded", "Visit consent recorded"
    DOCUMENT_UPLOADED = "document.uploaded", "Document uploaded"
    DOCUMENT_DOWNLOADED = "document.downloaded", "Document downloaded"
    DOCUMENT_DELETED = "document.deleted", "Document deleted"
    RETENTION_PURGED = "system.retention_purged", "Expired records purged"
