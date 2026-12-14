from datetime import date
from decimal import Decimal

from rest_framework import serializers

from apps.bookings.constants import WINDOW_BY_KEY
from apps.core.geo import maps_url
from apps.visits.models import (
    OBSERVATION_UNITS,
    ConsentKind,
    ConsentMethod,
    Observation,
    ObservationKind,
    Visit,
    VisitConsent,
)


def age_on(dob, on_date: date | None = None) -> int | None:
    if not dob:
        return None
    today = on_date or date.today()
    return today.year - dob.year - ((today.month, today.day) < (dob.month, dob.day))


def window_label(key: str) -> str:
    window = WINDOW_BY_KEY.get(key)
    if not window:
        return key
    return f"{window['label']} · {window['start'].strftime('%H:%M')}–{window['end'].strftime('%H:%M')}"


class NurseScheduleVisitSerializer(serializers.ModelSerializer):
    reference = serializers.CharField(source="appointment.reference", read_only=True)
    scheduled_date = serializers.DateField(source="appointment.scheduled_date", read_only=True)
    time_window = serializers.CharField(source="appointment.time_window", read_only=True)
    time_window_label = serializers.SerializerMethodField()
    service_name = serializers.CharField(source="appointment.service_name", read_only=True)
    recipient_name = serializers.CharField(source="appointment.recipient.full_name", read_only=True)
    area_name = serializers.CharField(source="appointment.area_name", read_only=True)
    address_line1 = serializers.CharField(source="appointment.address_line1", read_only=True)
    status_label = serializers.CharField(source="get_status_display", read_only=True)
    appointment_status = serializers.CharField(source="appointment.status", read_only=True)

    class Meta:
        model = Visit
        fields = [
            "id",
            "reference",
            "status",
            "status_label",
            "appointment_status",
            "scheduled_date",
            "time_window",
            "time_window_label",
            "service_name",
            "recipient_name",
            "area_name",
            "address_line1",
        ]

    def get_time_window_label(self, obj) -> str:
        return window_label(obj.appointment.time_window)


class ObservationSerializer(serializers.ModelSerializer):
    kind_label = serializers.CharField(source="get_kind_display", read_only=True)

    class Meta:
        model = Observation
        fields = ["id", "kind", "kind_label", "value", "unit", "notes", "recorded_at"]


class VisitConsentSerializer(serializers.ModelSerializer):
    kind_label = serializers.CharField(source="get_kind_display", read_only=True)
    method_label = serializers.CharField(source="get_method_display", read_only=True)

    class Meta:
        model = VisitConsent
        fields = [
            "id",
            "kind",
            "kind_label",
            "granted",
            "method",
            "method_label",
            "granted_by_name",
            "relationship",
            "note",
            "captured_at",
        ]


class VisitDetailSerializer(serializers.ModelSerializer):
    appointment = serializers.SerializerMethodField()
    patient = serializers.SerializerMethodField()
    status_label = serializers.CharField(source="get_status_display", read_only=True)
    observations = ObservationSerializer(many=True, read_only=True)
    consents = VisitConsentSerializer(many=True, read_only=True)

    class Meta:
        model = Visit
        fields = [
            "id",
            "status",
            "status_label",
            "started_at",
            "completed_at",
            "patient_present",
            "summary",
            "missed_reason",
            "appointment",
            "patient",
            "observations",
            "consents",
            "created_at",
            "updated_at",
        ]

    def get_appointment(self, obj) -> dict:
        appointment = obj.appointment
        return {
            "reference": appointment.reference,
            "service_name": appointment.service_name,
            "duration_minutes": appointment.duration_minutes,
            "scheduled_date": appointment.scheduled_date.isoformat(),
            "time_window": appointment.time_window,
            "time_window_label": window_label(appointment.time_window),
            "area_name": appointment.area_name,
            "address_line1": appointment.address_line1,
            "address_line2": appointment.address_line2,
            "address_instructions": appointment.address_instructions,
            "latitude": appointment.latitude,
            "longitude": appointment.longitude,
            "navigation_url": maps_url(
                latitude=appointment.latitude,
                longitude=appointment.longitude,
                address=f"{appointment.address_line1}, {appointment.area_name}, Nairobi",
            ),
            "contact_phone": appointment.contact_phone,
            "patient_notes": appointment.patient_notes,
            "status": appointment.status,
            "status_label": appointment.get_status_display(),
            "booking_consent_confirmed_at": appointment.consent_confirmed_at,
            "booking_consent_version": appointment.consent_version,
            "requested_by": appointment.owner.full_name,
        }

    def get_patient(self, obj) -> dict:
        recipient = obj.appointment.recipient
        return {
            "full_name": recipient.full_name,
            "age": age_on(recipient.date_of_birth),
            "relationship_label": recipient.get_relationship_display(),
            "phone": recipient.phone,
            "is_self": recipient.is_self,
            "authorisation_confirmed": recipient.authorisation_confirmed_at is not None,
        }


class VisitUpdateSerializer(serializers.Serializer):
    summary = serializers.CharField(max_length=4000, required=False, allow_blank=True)
    patient_present = serializers.BooleanField(required=False, allow_null=True)


class VisitStatusUpdateSerializer(serializers.Serializer):
    status = serializers.ChoiceField(choices=["en_route", "in_progress", "completed", "missed"])
    summary = serializers.CharField(max_length=4000, required=False, allow_blank=True)
    patient_present = serializers.BooleanField(required=False, allow_null=True)
    missed_reason = serializers.CharField(max_length=300, required=False, allow_blank=True)


OBSERVATION_RANGES = {
    ObservationKind.TEMPERATURE: (Decimal("30"), Decimal("45")),
    ObservationKind.PULSE: (Decimal("30"), Decimal("250")),
    ObservationKind.RESPIRATION: (Decimal("5"), Decimal("60")),
    ObservationKind.OXYGEN_SATURATION: (Decimal("50"), Decimal("100")),
    ObservationKind.SYSTOLIC_BP: (Decimal("50"), Decimal("300")),
    ObservationKind.DIASTOLIC_BP: (Decimal("20"), Decimal("200")),
    ObservationKind.BLOOD_GLUCOSE: (Decimal("1"), Decimal("50")),
    ObservationKind.WEIGHT: (Decimal("1"), Decimal("400")),
}


class ObservationInputSerializer(serializers.Serializer):
    kind = serializers.ChoiceField(choices=ObservationKind.choices)
    value = serializers.DecimalField(
        max_digits=6, decimal_places=2, required=False, allow_null=True
    )
    notes = serializers.CharField(max_length=1000, required=False, allow_blank=True)

    def validate(self, attrs):
        kind = attrs["kind"]
        value = attrs.get("value")
        notes = attrs.get("notes", "").strip()
        if kind == ObservationKind.NOTE:
            if value is not None:
                raise serializers.ValidationError({"value": "A note does not have a numeric value."})
            if len(notes) < 3:
                raise serializers.ValidationError({"notes": "Add a short clinical note."})
            return attrs
        if value is None:
            raise serializers.ValidationError({"value": "Enter the measured value."})
        low, high = OBSERVATION_RANGES[kind]
        if value < low or value > high:
            raise serializers.ValidationError(
                {"value": f"Enter a value between {low} and {high}."}
            )
        return attrs


class ObservationBatchSerializer(serializers.Serializer):
    observations = ObservationInputSerializer(many=True, allow_empty=False)

    def validate_observations(self, observations):
        if len(observations) > 20:
            raise serializers.ValidationError("Record 20 observations or fewer at one time.")
        kinds = [item["kind"] for item in observations]
        if len(kinds) != len(set(kinds)):
            raise serializers.ValidationError("Each measurement can appear only once in a batch.")
        return observations


class VisitConsentInputSerializer(serializers.Serializer):
    kind = serializers.ChoiceField(choices=ConsentKind.choices)
    granted = serializers.BooleanField()
    method = serializers.ChoiceField(choices=ConsentMethod.choices)
    granted_by_name = serializers.CharField(min_length=2, max_length=120)
    relationship = serializers.CharField(max_length=60, required=False, allow_blank=True)
    note = serializers.CharField(max_length=500, required=False, allow_blank=True)
