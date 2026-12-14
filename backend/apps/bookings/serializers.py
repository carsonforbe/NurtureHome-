from decimal import Decimal

from django.conf import settings
from django.utils import timezone
from rest_framework import serializers

from apps.accounts.serializers import normalise_phone
from apps.catalogue.models import Service, ServiceArea
from apps.catalogue.serializers import ServiceAreaSerializer, ServiceSerializer
from apps.core.api_errors import BusinessError
from apps.core.geo import maps_url
from apps.messaging.phone import dial_number
from apps.patients.models import CareRecipient
from apps.patients.serializers import CareRecipientSerializer

from .constants import WINDOW_BY_KEY, TIME_WINDOW_CHOICES
from .models import Appointment, AppointmentStatus
from .services import active_appointments, valid_booking_date, window_start, earliest_bookable_start


class AvailabilityQuerySerializer(serializers.Serializer):
    date_from = serializers.DateField(required=False)
    date_to = serializers.DateField(required=False)

    def validate(self, attrs):
        if attrs.get("date_from") and attrs.get("date_to"):
            if attrs["date_to"] < attrs["date_from"]:
                raise serializers.ValidationError("End date must be on or after the start date.")
        return attrs


class AppointmentCreateSerializer(serializers.Serializer):
    service = serializers.SlugField()
    recipient_id = serializers.UUIDField()
    area_id = serializers.UUIDField()
    address_line1 = serializers.CharField(min_length=5, max_length=200)
    address_line2 = serializers.CharField(max_length=200, required=False, allow_blank=True)
    address_instructions = serializers.CharField(
        max_length=300, required=False, allow_blank=True
    )
    latitude = serializers.DecimalField(
        max_digits=9, decimal_places=6, required=False, allow_null=True
    )
    longitude = serializers.DecimalField(
        max_digits=9, decimal_places=6, required=False, allow_null=True
    )
    contact_phone = serializers.CharField(max_length=24)
    scheduled_date = serializers.DateField()
    time_window = serializers.ChoiceField(choices=TIME_WINDOW_CHOICES)
    patient_notes = serializers.CharField(max_length=1000, required=False, allow_blank=True)
    consent_to_care = serializers.BooleanField(write_only=True)
    consent_to_share = serializers.BooleanField(write_only=True)

    def validate_contact_phone(self, value: str) -> str:
        return normalise_phone(value)

    def validate(self, attrs):
        request = self.context["request"]
        service = Service.objects.filter(slug=attrs["service"], is_active=True).first()
        if service is None:
            raise serializers.ValidationError({"service": "This service is not available."})
        area = ServiceArea.objects.filter(pk=attrs["area_id"], is_active=True).first()
        if area is None:
            raise serializers.ValidationError(
                {"area_id": "We do not currently cover that area. Choose a listed service area."}
            )
        recipient = CareRecipient.objects.filter(
            pk=attrs["recipient_id"], owner=request.user
        ).first()
        if recipient is None:
            raise serializers.ValidationError(
                {"recipient_id": "Choose a care recipient on your account."}
            )
        if not recipient.is_self and recipient.authorisation_confirmed_at is None:
            raise serializers.ValidationError(
                {"recipient_id": "Add authorisation for this person before booking."}
            )

        latitude = attrs.get("latitude")
        longitude = attrs.get("longitude")
        if (latitude is None) != (longitude is None):
            raise serializers.ValidationError(
                {"location": "Send both the latitude and the longitude, or neither."}
            )
        if latitude is not None:
            if not Decimal("-90") <= latitude <= Decimal("90"):
                raise serializers.ValidationError(
                    {"latitude": "Latitude must be between -90 and 90."}
                )
            if not Decimal("-180") <= longitude <= Decimal("180"):
                raise serializers.ValidationError(
                    {"longitude": "Longitude must be between -180 and 180."}
                )
            if not area.covers(latitude, longitude):
                raise serializers.ValidationError(
                    {
                        "area_id": (
                            f"This pin is outside the {area.name} service area. "
                            "Choose the correct area or move the pin."
                        )
                    }
                )

        if not attrs.get("consent_to_care"):
            raise serializers.ValidationError(
                {"consent_to_care": "Confirm that care may be provided to this person."}
            )
        if not attrs.get("consent_to_share"):
            raise serializers.ValidationError(
                {"consent_to_share": "Confirm that relevant details may be shared with the assigned nurse."}
            )

        on_date = attrs["scheduled_date"]
        if not valid_booking_date(on_date):
            raise serializers.ValidationError(
                {"scheduled_date": "Choose a date within the next 14 days, Monday to Saturday."}
            )
        if on_date == timezone.localdate() and window_start(on_date, attrs["time_window"]) <= earliest_bookable_start():
            raise serializers.ValidationError(
                {
                    "time_window": f"Choose a later time. We need at least {settings.BOOKING_LEAD_HOURS} hours notice."
                }
            )

        duplicate = active_appointments().filter(
            owner=request.user,
            recipient=recipient,
            service=service,
            scheduled_date=on_date,
            time_window=attrs["time_window"],
        ).exists()
        if duplicate:
            raise serializers.ValidationError(
                {"non_field_errors": ["You already have this visit requested."]}
            )

        attrs["_service"] = service
        attrs["_area"] = area
        attrs["_recipient"] = recipient
        return attrs

    def create(self, validated_data):
        from .services import create_appointment

        request = self.context["request"]
        payload = {
            "latitude": validated_data.get("latitude"),
            "longitude": validated_data.get("longitude"),
            "address_line1": validated_data["address_line1"].strip(),
            "address_line2": validated_data.get("address_line2", "").strip(),
            "address_instructions": validated_data.get("address_instructions", "").strip(),
            "contact_phone": validated_data["contact_phone"],
            "patient_notes": validated_data.get("patient_notes", "").strip(),
        }
        return create_appointment(
            owner=request.user,
            recipient=validated_data["_recipient"],
            service=validated_data["_service"],
            area=validated_data["_area"],
            scheduled_date=validated_data["scheduled_date"],
            time_window=validated_data["time_window"],
            **payload,
        )


class AppointmentSerializer(serializers.ModelSerializer):
    service = ServiceSerializer(read_only=True)
    area = ServiceAreaSerializer(read_only=True)
    recipient = CareRecipientSerializer(read_only=True)
    status_label = serializers.CharField(source="get_status_display", read_only=True)
    time_window_label = serializers.SerializerMethodField()
    nurse_name = serializers.SerializerMethodField()
    nurse_phone = serializers.SerializerMethodField()
    office_phone = serializers.SerializerMethodField()
    visit_status = serializers.SerializerMethodField()
    visit_status_label = serializers.SerializerMethodField()
    navigation_url = serializers.SerializerMethodField()

    class Meta:
        model = Appointment
        fields = [
            "reference",
            "status",
            "status_label",
            "service",
            "service_name",
            "duration_minutes",
            "area",
            "area_name",
            "address_line1",
            "address_line2",
            "address_instructions",
            "latitude",
            "longitude",
            "navigation_url",
            "contact_phone",
            "scheduled_date",
            "time_window",
            "time_window_label",
            "price_kes",
            "delivery_fee_kes",
            "total_kes",
            "patient_notes",
            "recipient",
            "nurse_name",
            "nurse_phone",
            "office_phone",
            "visit_status",
            "visit_status_label",
            "consent_confirmed_at",
            "cancellation_reason",
            "cancelled_at",
            "created_at",
        ]
        read_only_fields = fields

    def get_time_window_label(self, obj) -> str:
        window = WINDOW_BY_KEY.get(obj.time_window)
        if not window:
            return obj.time_window
        return f"{window['label']} · {window['start'].strftime('%H:%M')}–{window['end'].strftime('%H:%M')}"

    def get_nurse_name(self, obj) -> str | None:
        return obj.assigned_nurse.full_name if obj.assigned_nurse else None

    def get_nurse_phone(self, obj) -> str:
        """The nurse's number for a call-back, and only once a nurse is assigned.

        This serializer is returned only to the booking owner, so the number is not
        published to anyone else.
        """
        nurse = obj.assigned_nurse
        return dial_number(nurse.phone) if nurse else ""

    def get_office_phone(self, obj) -> str:
        return dial_number(settings.OFFICE_PHONE)

    def get_visit_status(self, obj) -> str | None:
        visit = getattr(obj, "visit", None)
        return visit.status if visit else None

    def get_visit_status_label(self, obj) -> str | None:
        visit = getattr(obj, "visit", None)
        return visit.get_status_display() if visit else None

    def get_navigation_url(self, obj) -> str:
        address = f"{obj.address_line1}, {obj.area_name}, Nairobi"
        return maps_url(latitude=obj.latitude, longitude=obj.longitude, address=address)


class CancelAppointmentSerializer(serializers.Serializer):
    reason = serializers.CharField(max_length=300, required=False, allow_blank=True)
