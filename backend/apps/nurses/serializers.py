from django.utils import timezone
from rest_framework import serializers

from apps.visits.serializers import NurseScheduleVisitSerializer

from .models import (
    CredentialStatus,
    NurseAvailability,
    NurseCredential,
    NurseDocument,
    NurseProfile,
    NurseTimeOff,
)


class NurseProfileSerializer(serializers.ModelSerializer):
    full_name = serializers.CharField(source="user.full_name", read_only=True)
    email = serializers.EmailField(source="user.email", read_only=True)
    verified = serializers.BooleanField(read_only=True)
    is_assignable = serializers.BooleanField(read_only=True)
    assignability_reason = serializers.CharField(read_only=True)
    service_ids = serializers.PrimaryKeyRelatedField(
        source="services", many=True, read_only=True
    )

    class Meta:
        model = NurseProfile
        fields = [
            "id",
            "full_name",
            "email",
            "registration_number",
            "license_expiry",
            "qualifications",
            "specialities",
            "service_ids",
            "years_experience",
            "bio",
            "is_accepting_visits",
            "verified",
            "verified_at",
            "verification_note",
            "is_assignable",
            "assignability_reason",
            "created_at",
            "updated_at",
        ]
        read_only_fields = [
            "id",
            "full_name",
            "email",
            "verified",
            "verified_at",
            "verification_note",
            "is_assignable",
            "assignability_reason",
            "created_at",
            "updated_at",
        ]

    def validate_years_experience(self, value):
        if value is not None and value > 60:
            raise serializers.ValidationError("Enter 60 years or less.")
        return value

    def validate_specialities(self, value: str) -> str:
        return ", ".join(part.strip() for part in value.split(",") if part.strip())[:240]


class NurseDocumentSerializer(serializers.ModelSerializer):
    download_path = serializers.SerializerMethodField()
    credential_title = serializers.SerializerMethodField()

    class Meta:
        model = NurseDocument
        fields = [
            "id",
            "original_name",
            "content_type",
            "size_bytes",
            "sha256",
            "credential_title",
            "download_path",
            "uploaded_at",
        ]
        read_only_fields = fields

    def get_download_path(self, obj) -> str:
        return f"/api/v1/nurses/documents/{obj.pk}/download"

    def get_credential_title(self, obj) -> str | None:
        return obj.credential.title if obj.credential_id else None


class NurseDocumentUploadSerializer(serializers.Serializer):
    file = serializers.FileField()
    credential_id = serializers.UUIDField(required=False, allow_null=True)


class NurseCredentialSerializer(serializers.ModelSerializer):
    kind_label = serializers.CharField(source="get_kind_display", read_only=True)
    status_label = serializers.CharField(source="get_status_display", read_only=True)
    is_current = serializers.BooleanField(read_only=True)

    class Meta:
        model = NurseCredential
        fields = [
            "id",
            "kind",
            "kind_label",
            "title",
            "reference_number",
            "issuer",
            "issued_on",
            "expires_on",
            "status",
            "status_label",
            "review_note",
            "is_current",
            "verified_at",
            "created_at",
            "updated_at",
        ]
        read_only_fields = [
            "id",
            "status",
            "status_label",
            "review_note",
            "verified_at",
            "is_current",
            "created_at",
            "updated_at",
        ]

    def validate(self, attrs):
        issued = attrs.get("issued_on", getattr(self.instance, "issued_on", None))
        expires = attrs.get("expires_on", getattr(self.instance, "expires_on", None))
        if issued and expires and expires < issued:
            raise serializers.ValidationError(
                {"expires_on": "The expiry date must be on or after the issue date."}
            )
        if self.instance is not None and self.instance.status == CredentialStatus.VERIFIED:
            raise serializers.ValidationError(
                "A verified credential cannot be changed. Contact an administrator."
            )
        if self.instance is not None and self.instance.status == CredentialStatus.REJECTED:
            protected = set(attrs) - {"title", "issuer", "reference_number"}
            if protected:
                raise serializers.ValidationError(
                    "A rejected credential can only correct its title or reference."
                )
        return attrs


class AvailabilitySlotSerializer(serializers.Serializer):
    weekday = serializers.IntegerField(min_value=0, max_value=6)
    start_time = serializers.TimeField()
    end_time = serializers.TimeField()

    def validate(self, attrs):
        if attrs["end_time"] <= attrs["start_time"]:
            raise serializers.ValidationError("The end time must be after the start time.")
        return attrs


class AvailabilityUpdateSerializer(serializers.Serializer):
    slots = AvailabilitySlotSerializer(many=True, allow_empty=True)

    def validate_slots(self, slots):
        seen_days = {}
        for slot in slots:
            if slot["weekday"] == 6:
                raise serializers.ValidationError(
                    "Sunday visits are not offered. Choose Monday to Saturday."
                )
            for other in seen_days.get(slot["weekday"], []):
                if slot["start_time"] < other["end_time"] and slot["end_time"] > other["start_time"]:
                    raise serializers.ValidationError(
                        "Two windows overlap on the same day."
                    )
            seen_days.setdefault(slot["weekday"], []).append(slot)
        return slots


class NurseTimeOffSerializer(serializers.ModelSerializer):
    class Meta:
        model = NurseTimeOff
        fields = ["id", "start_date", "end_date", "reason", "created_at"]
        read_only_fields = ["id", "created_at"]

    def validate(self, attrs):
        start = attrs["start_date"]
        end = attrs["end_date"]
        if end < start:
            raise serializers.ValidationError(
                {"end_date": "The end date must be on or after the start date."}
            )
        if start < timezone.localdate():
            raise serializers.ValidationError(
                {"start_date": "Time off cannot start in the past."}
            )
        if (end - start).days > 120:
            raise serializers.ValidationError(
                {"end_date": "Enter a period of 120 days or less."}
            )
        return attrs


class NurseScheduleResponseSerializer(serializers.Serializer):
    date_from = serializers.DateField()
    date_to = serializers.DateField()
    profile = NurseProfileSerializer()
    availability = AvailabilitySlotSerializer(many=True)
    time_off = NurseTimeOffSerializer(many=True)
    visits = NurseScheduleVisitSerializer(many=True)
