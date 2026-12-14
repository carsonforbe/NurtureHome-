from django.utils import timezone
from rest_framework import serializers

from apps.accounts.serializers import normalise_phone

from .models import CareRecipient, PatientProfile, Relationship


class PatientProfileSerializer(serializers.ModelSerializer):
    class Meta:
        model = PatientProfile
        fields = [
            "date_of_birth",
            "preferred_language",
            "emergency_contact_name",
            "emergency_contact_phone",
        ]

    def validate_emergency_contact_phone(self, value: str) -> str:
        if not value:
            return value
        return normalise_phone(value)

    def validate_date_of_birth(self, value):
        if value and value >= timezone.localdate():
            raise serializers.ValidationError("Date of birth must be in the past.")
        return value


class CareRecipientSerializer(serializers.ModelSerializer):
    relationship_label = serializers.CharField(source="get_relationship_display", read_only=True)
    consent_to_care = serializers.BooleanField(write_only=True, required=False)
    authorisation_note = serializers.CharField(
        max_length=300, required=False, allow_blank=True
    )

    class Meta:
        model = CareRecipient
        fields = [
            "id",
            "full_name",
            "relationship",
            "relationship_label",
            "date_of_birth",
            "phone",
            "is_self",
            "authorisation_note",
            "authorisation_confirmed_at",
            "consent_to_care",
            "created_at",
        ]
        read_only_fields = [
            "id",
            "is_self",
            "relationship_label",
            "authorisation_confirmed_at",
            "created_at",
        ]

    def validate(self, attrs):
        if self.instance is not None and self.instance.is_self:
            protected = set(attrs) - {"full_name", "date_of_birth", "phone"}
            if protected:
                raise serializers.ValidationError(
                    "Your own care record only allows name, date of birth and phone changes."
                )
            return attrs

        if "relationship" in attrs and attrs["relationship"] == Relationship.SELF:
            raise serializers.ValidationError(
                {"relationship": "Add family members with the relationship that applies to them."}
            )
        note = attrs.get("authorisation_note", getattr(self.instance, "authorisation_note", ""))
        consent = attrs.get("consent_to_care")
        if self.instance is None:
            if not note or len(note.strip()) < 10:
                raise serializers.ValidationError(
                    {
                        "authorisation_note": "Explain how you are authorised to arrange care for this person."
                    }
                )
            if consent is not True:
                raise serializers.ValidationError(
                    {"consent_to_care": "Confirm that you have this person's permission."}
                )
            if attrs.get("relationship") in (None, Relationship.SELF):
                raise serializers.ValidationError(
                    {"relationship": "Choose your relationship to this person."}
                )
        return attrs

    def validate_phone(self, value: str) -> str:
        if not value:
            return value
        return normalise_phone(value)

    def validate_date_of_birth(self, value):
        if value and value >= timezone.localdate():
            raise serializers.ValidationError("Date of birth must be in the past.")
        return value

    def create(self, validated_data):
        validated_data.pop("consent_to_care", None)
        validated_data["owner"] = self.context["request"].user
        validated_data["authorisation_confirmed_at"] = timezone.now()
        return super().create(validated_data)

    def update(self, instance, validated_data):
        validated_data.pop("consent_to_care", None)
        return super().update(instance, validated_data)
