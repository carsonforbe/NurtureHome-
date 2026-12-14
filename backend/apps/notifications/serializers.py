from django.conf import settings
from rest_framework import serializers

from apps.messaging.phone import dial_number
from apps.messaging.sms import sms_configured

from .models import Notification, NotificationPreference


class NotificationSerializer(serializers.ModelSerializer):
    kind_label = serializers.CharField(source="get_kind_display", read_only=True)
    is_read = serializers.BooleanField(read_only=True)

    class Meta:
        model = Notification
        fields = ["id", "kind", "kind_label", "title", "body", "link", "is_read", "read_at", "created_at"]
        read_only_fields = fields


class NotificationPreferenceSerializer(serializers.ModelSerializer):
    sms_available = serializers.SerializerMethodField()
    support_phone = serializers.SerializerMethodField()

    class Meta:
        model = NotificationPreference
        fields = [
            "email_enabled",
            "sms_enabled",
            "visit_reminders",
            "appointment_updates",
            "sms_available",
            "support_phone",
            "updated_at",
        ]
        read_only_fields = ["sms_available", "support_phone", "updated_at"]

    def get_sms_available(self, obj) -> bool:
        """The account holder may see that no gateway is set, so no text can arrive."""
        return sms_configured()

    def get_support_phone(self, obj) -> str:
        return dial_number(settings.OFFICE_PHONE)
