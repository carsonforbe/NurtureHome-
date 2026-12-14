from django.contrib import admin

from .models import Observation, Visit, VisitConsent


class ObservationInline(admin.TabularInline):
    model = Observation
    extra = 0
    readonly_fields = ("recorded_by", "kind", "value", "unit", "notes", "recorded_at")
    can_delete = False


class ConsentInline(admin.TabularInline):
    model = VisitConsent
    extra = 0
    readonly_fields = (
        "kind",
        "granted",
        "method",
        "granted_by_name",
        "relationship",
        "note",
        "captured_by",
        "captured_at",
    )
    can_delete = False


@admin.register(Visit)
class VisitAdmin(admin.ModelAdmin):
    list_display = (
        "appointment",
        "nurse",
        "status",
        "started_at",
        "completed_at",
        "updated_at",
    )
    list_filter = ("status", "appointment__scheduled_date")
    search_fields = (
        "appointment__reference",
        "nurse__email",
        "appointment__recipient__full_name",
    )
    readonly_fields = ("created_at", "updated_at")
    raw_id_fields = ("appointment", "nurse")
    inlines = [ObservationInline, ConsentInline]


@admin.register(Observation)
class ObservationAdmin(admin.ModelAdmin):
    list_display = ("visit", "kind", "value", "unit", "recorded_by", "recorded_at")
    list_filter = ("kind",)
    search_fields = ("visit__appointment__reference", "notes")
    readonly_fields = ("visit", "recorded_by", "kind", "value", "unit", "notes", "recorded_at")

    def has_add_permission(self, request):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(VisitConsent)
class VisitConsentAdmin(admin.ModelAdmin):
    list_display = ("visit", "kind", "granted", "method", "granted_by_name", "captured_at")
    list_filter = ("kind", "granted", "method")
    search_fields = ("visit__appointment__reference", "granted_by_name")
    readonly_fields = (
        "visit",
        "kind",
        "granted",
        "method",
        "granted_by_name",
        "relationship",
        "note",
        "captured_by",
        "captured_at",
    )

    def has_add_permission(self, request):
        return False

    def has_delete_permission(self, request, obj=None):
        return False
