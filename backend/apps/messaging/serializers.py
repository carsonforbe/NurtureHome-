import re

from rest_framework import serializers

from .models import MessageTemplate, OutboundMessage
from .templates import ALLOWED_CONTEXT_KEYS, SMS_LIMIT

PLACEHOLDER = re.compile(r"{{\s*([a-zA-Z_][a-zA-Z0-9_]*)\s*}}")


class OutboundMessageSerializer(serializers.ModelSerializer):
    channel_label = serializers.CharField(source="get_channel_display", read_only=True)
    kind_label = serializers.CharField(source="get_kind_display", read_only=True)
    status_label = serializers.CharField(source="get_status_display", read_only=True)
    user_name = serializers.SerializerMethodField()
    appointment_reference = serializers.SerializerMethodField()
    is_retryable = serializers.BooleanField(read_only=True)

    class Meta:
        model = OutboundMessage
        fields = [
            "id",
            "channel",
            "channel_label",
            "kind",
            "kind_label",
            "to_address",
            "subject",
            "body",
            "status",
            "status_label",
            "attempts",
            "last_error",
            "provider",
            "provider_reference",
            "user_name",
            "appointment_reference",
            "is_retryable",
            "next_attempt_at",
            "queued_at",
            "sent_at",
        ]
        read_only_fields = fields

    def get_user_name(self, obj) -> str | None:
        return obj.user.full_name if obj.user_id else None

    def get_appointment_reference(self, obj) -> str | None:
        return obj.appointment.reference if obj.appointment_id else None


class MessageTemplateSerializer(serializers.ModelSerializer):
    kind_label = serializers.CharField(source="get_kind_display", read_only=True)
    channel_label = serializers.CharField(source="get_channel_display", read_only=True)

    class Meta:
        model = MessageTemplate
        fields = [
            "id",
            "key",
            "kind_label",
            "channel",
            "channel_label",
            "subject",
            "body",
            "is_active",
            "updated_at",
        ]
        read_only_fields = ["id", "kind_label", "channel_label", "updated_at"]

    def validate(self, attrs):
        channel = attrs.get("channel", getattr(self.instance, "channel", ""))
        body = attrs.get("body", getattr(self.instance, "body", ""))
        unknown = sorted(set(PLACEHOLDER.findall(body)) - ALLOWED_CONTEXT_KEYS)
        if unknown:
            raise serializers.ValidationError(
                {
                    "body": (
                        "Only these placeholders are allowed: "
                        + ", ".join(sorted(ALLOWED_CONTEXT_KEYS))
                        + f". Remove: {', '.join(unknown)}."
                    )
                }
            )
        if channel == "sms" and len(body) > SMS_LIMIT:
            raise serializers.ValidationError(
                {"body": f"An SMS must be {SMS_LIMIT} characters or fewer."}
            )
        if channel == "email" and not attrs.get("subject", getattr(self.instance, "subject", "")):
            raise serializers.ValidationError({"subject": "An email needs a subject."})
        return attrs


class ReminderRunSerializer(serializers.Serializer):
    queued = serializers.IntegerField(read_only=True)
    skipped = serializers.IntegerField(read_only=True)
