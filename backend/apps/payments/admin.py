from django.contrib import admin

from .models import GatewayTransaction, PaymentEvent, RefundRequest


@admin.register(GatewayTransaction)
class GatewayTransactionAdmin(admin.ModelAdmin):
    list_display = (
        "reference",
        "appointment",
        "amount_kes",
        "status",
        "channel",
        "initiated_at",
    )
    list_filter = ("status", "channel")
    search_fields = ("reference", "appointment__reference", "email")
    readonly_fields = ("initiated_at", "updated_at", "raw_response")


@admin.register(PaymentEvent)
class PaymentEventAdmin(admin.ModelAdmin):
    list_display = ("event_type", "reference", "outcome", "signature_valid", "received_at")
    list_filter = ("event_type", "outcome", "signature_valid")
    search_fields = ("reference", "event_key")
    readonly_fields = ("event_key", "payload", "received_at")


@admin.register(RefundRequest)
class RefundRequestAdmin(admin.ModelAdmin):
    list_display = ("transaction", "amount_kes", "status", "requested_by", "created_at")
    list_filter = ("status",)
    search_fields = ("transaction__reference", "provider_reference")
    readonly_fields = ("raw_response", "created_at")
