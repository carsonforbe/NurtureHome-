from django.contrib import admin

from .models import Appointment


@admin.register(Appointment)
class AppointmentAdmin(admin.ModelAdmin):
    list_display = (
        "reference",
        "scheduled_date",
        "time_window",
        "recipient",
        "service_name",
        "area_name",
        "status",
        "total_kes",
    )
    list_filter = ("status", "scheduled_date", "area", "service")
    search_fields = ("reference", "recipient__full_name", "owner__email", "contact_phone")
    readonly_fields = (
        "reference",
        "service_name",
        "service_slug",
        "duration_minutes",
        "area_name",
        "price_kes",
        "delivery_fee_kes",
        "total_kes",
        "consent_confirmed_at",
        "consent_version",
        "created_at",
        "updated_at",
    )
    raw_id_fields = ("owner", "recipient", "service", "area", "assigned_nurse")
    date_hierarchy = "scheduled_date"

    def has_add_permission(self, request):
        # Bookings must be created through the booking service so slot rules hold.
        return False
