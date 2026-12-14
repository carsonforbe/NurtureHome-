from django.contrib import admin

from .models import Complaint, Payment


@admin.register(Complaint)
class ComplaintAdmin(admin.ModelAdmin):
    list_display = ("reference", "subject", "category", "status", "raised_by_name", "created_at")
    list_filter = ("status", "category")
    search_fields = ("reference", "subject", "raised_by_name", "raised_by_email")
    readonly_fields = ("reference", "created_at", "updated_at")


@admin.register(Payment)
class PaymentAdmin(admin.ModelAdmin):
    list_display = ("reference", "appointment", "amount_kes", "method", "status", "received_on")
    list_filter = ("status", "method")
    search_fields = ("reference", "appointment__reference", "receipt_number")
    readonly_fields = ("reference", "created_at", "updated_at", "refunded_at")
