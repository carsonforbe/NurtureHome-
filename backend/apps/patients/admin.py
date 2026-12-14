from django.contrib import admin

from .models import CareRecipient, PatientProfile


@admin.register(PatientProfile)
class PatientProfileAdmin(admin.ModelAdmin):
    list_display = ("user", "date_of_birth", "preferred_language", "updated_at")
    search_fields = ("user__email", "user__full_name")
    readonly_fields = ("created_at", "updated_at")


@admin.register(CareRecipient)
class CareRecipientAdmin(admin.ModelAdmin):
    list_display = ("full_name", "owner", "relationship", "is_self", "authorisation_confirmed_at")
    list_filter = ("relationship", "is_self")
    search_fields = ("full_name", "owner__email")
    readonly_fields = ("created_at", "updated_at")
