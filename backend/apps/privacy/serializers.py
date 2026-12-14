from rest_framework import serializers

from .models import DataSubjectRequest, RequestStatus, RequestType


class DataSubjectRequestSerializer(serializers.ModelSerializer):
    request_type_label = serializers.CharField(source="get_request_type_display", read_only=True)
    status_label = serializers.CharField(source="get_status_display", read_only=True)
    is_overdue = serializers.BooleanField(read_only=True)
    user_email = serializers.EmailField(source="user.email", read_only=True)
    user_name = serializers.CharField(source="user.full_name", read_only=True)

    class Meta:
        model = DataSubjectRequest
        fields = [
            "id",
            "reference",
            "request_type",
            "request_type_label",
            "details",
            "status",
            "status_label",
            "is_overdue",
            "user_email",
            "user_name",
            "received_at",
            "due_at",
            "completed_at",
            "outcome_note",
        ]
        read_only_fields = fields


class CreateDataSubjectRequestSerializer(serializers.Serializer):
    request_type = serializers.ChoiceField(choices=RequestType.choices)
    details = serializers.CharField(max_length=2000, allow_blank=True, required=False)


class AnswerDataSubjectRequestSerializer(serializers.Serializer):
    status = serializers.ChoiceField(choices=RequestStatus.choices)
    note = serializers.CharField(
        max_length=1000, required=False, allow_blank=True, default=""
    )
