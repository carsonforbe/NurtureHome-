from django.contrib import admin
from django.utils import timezone

from .models import (
    CredentialStatus,
    NurseAvailability,
    NurseCredential,
    NurseDocument,
    NurseProfile,
    NurseTimeOff,
)


class NurseCredentialInline(admin.TabularInline):
    model = NurseCredential
    extra = 0
    readonly_fields = ("verified_at", "verified_by", "created_at")


class NurseAvailabilityInline(admin.TabularInline):
    model = NurseAvailability
    extra = 0


@admin.register(NurseProfile)
class NurseProfileAdmin(admin.ModelAdmin):
    list_display = (
        "user",
        "registration_number",
        "license_expiry",
        "is_accepting_visits",
        "verified",
        "updated_at",
    )
    list_filter = ("is_accepting_visits", "verified_at")
    search_fields = ("user__email", "user__full_name", "registration_number")
    readonly_fields = ("verified_at", "verified_by", "created_at", "updated_at")
    inlines = [NurseCredentialInline, NurseAvailabilityInline]
    actions = ["verify_profiles", "unverify_profiles"]

    @admin.action(description="Verify selected nurse profiles")
    def verify_profiles(self, request, queryset):
        queryset.update(verified_at=timezone.now(), verified_by=request.user)

    @admin.action(description="Remove verification from selected nurse profiles")
    def unverify_profiles(self, request, queryset):
        queryset.update(verified_at=None, verified_by=None)


@admin.register(NurseCredential)
class NurseCredentialAdmin(admin.ModelAdmin):
    list_display = ("title", "profile", "kind", "status", "expires_on", "created_at")
    list_filter = ("kind", "status")
    search_fields = ("profile__user__email", "reference_number", "title")
    readonly_fields = ("verified_at", "verified_by", "created_at", "updated_at")
    actions = ["verify_credentials", "reject_credentials"]

    @admin.action(description="Mark selected credentials verified")
    def verify_credentials(self, request, queryset):
        queryset.update(
            status=CredentialStatus.VERIFIED,
            verified_at=timezone.now(),
            verified_by=request.user,
        )

    @admin.action(description="Reject selected credentials")
    def reject_credentials(self, request, queryset):
        queryset.update(
            status=CredentialStatus.REJECTED,
            verified_at=timezone.now(),
            verified_by=request.user,
        )


@admin.register(NurseDocument)
class NurseDocumentAdmin(admin.ModelAdmin):
    list_display = ("original_name", "profile", "credential", "size_bytes", "uploaded_at")
    search_fields = ("original_name", "profile__user__email", "sha256")
    readonly_fields = (
        "profile",
        "credential",
        "original_name",
        "content_type",
        "size_bytes",
        "sha256",
        "storage_name",
        "uploaded_at",
    )

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False


@admin.register(NurseTimeOff)
class NurseTimeOffAdmin(admin.ModelAdmin):
    list_display = ("profile", "start_date", "end_date", "reason")
    list_filter = ("start_date",)
    search_fields = ("profile__user__email", "reason")
