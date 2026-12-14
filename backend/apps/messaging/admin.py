from django.contrib import admin

from .models import MessageTemplate, OutboundMessage


@admin.register(MessageTemplate)
class MessageTemplateAdmin(admin.ModelAdmin):
    list_display = ("key", "channel", "is_active", "updated_at")
    list_filter = ("channel", "is_active")
    search_fields = ("key", "body")


@admin.register(OutboundMessage)
class OutboundMessageAdmin(admin.ModelAdmin):
    list_display = ("channel", "kind", "to_address", "status", "attempts", "queued_at")
    list_filter = ("channel", "status", "kind")
    search_fields = ("to_address", "user__email", "appointment__reference")
    readonly_fields = (
        "user",
        "appointment",
        "channel",
        "kind",
        "to_address",
        "subject",
        "body",
        "status",
        "attempts",
        "last_error",
        "provider",
        "provider_reference",
        "dedupe_key",
        "next_attempt_at",
        "queued_at",
        "sent_at",
        "updated_at",
    )

    def has_add_permission(self, request):
        return False
