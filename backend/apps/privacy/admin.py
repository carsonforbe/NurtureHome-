from django.contrib import admin

from .models import DataSubjectRequest


@admin.register(DataSubjectRequest)
class DataSubjectRequestAdmin(admin.ModelAdmin):
    list_display = (
        "reference",
        "user",
        "request_type",
        "status",
        "received_at",
        "due_at",
    )
    list_filter = ("request_type", "status")
    search_fields = ("reference", "user__email", "user__full_name")
    readonly_fields = ("reference", "received_at", "due_at", "completed_at")
