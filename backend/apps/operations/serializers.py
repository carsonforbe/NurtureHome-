from decimal import Decimal

from rest_framework import serializers

from apps.bookings.constants import TIME_WINDOW_CHOICES
from apps.bookings.models import Appointment
from apps.catalogue.models import Service, ServiceArea
from apps.core.geo import maps_url
from apps.nurses.models import NurseCredential, NurseDocument, NurseProfile
from apps.visits.serializers import window_label

from .models import (
    Complaint,
    ComplaintCategory,
    ComplaintStatus,
    Payment,
    PaymentMethod,
    PaymentStatus,
)


class OperationsAppointmentSerializer(serializers.ModelSerializer):
    recipient_name = serializers.CharField(source="recipient.full_name", read_only=True)
    owner_name = serializers.CharField(source="owner.full_name", read_only=True)
    owner_email = serializers.CharField(source="owner.email", read_only=True)
    status_label = serializers.CharField(source="get_status_display", read_only=True)
    time_window_label = serializers.SerializerMethodField()
    assigned_nurse_name = serializers.SerializerMethodField()
    assigned_nurse_id = serializers.SerializerMethodField()
    visit_status = serializers.SerializerMethodField()
    visit_status_label = serializers.SerializerMethodField()
    navigation_url = serializers.SerializerMethodField()

    class Meta:
        model = Appointment
        fields = [
            "reference",
            "status",
            "status_label",
            "service_name",
            "recipient_name",
            "owner_name",
            "owner_email",
            "area_name",
            "address_line1",
            "latitude",
            "longitude",
            "navigation_url",
            "contact_phone",
            "scheduled_date",
            "time_window",
            "time_window_label",
            "total_kes",
            "patient_notes",
            "assigned_nurse_id",
            "assigned_nurse_name",
            "visit_status",
            "visit_status_label",
            "created_at",
        ]

    def get_time_window_label(self, obj) -> str:
        return window_label(obj.time_window)

    def get_assigned_nurse_name(self, obj) -> str | None:
        return obj.assigned_nurse.full_name if obj.assigned_nurse else None

    def get_assigned_nurse_id(self, obj) -> str | None:
        return str(obj.assigned_nurse_id) if obj.assigned_nurse_id else None

    def get_visit_status(self, obj) -> str | None:
        visit = getattr(obj, "visit", None)
        return visit.status if visit else None

    def get_visit_status_label(self, obj) -> str | None:
        visit = getattr(obj, "visit", None)
        return visit.get_status_display() if visit else None

    def get_navigation_url(self, obj) -> str:
        return maps_url(
            latitude=obj.latitude,
            longitude=obj.longitude,
            address=f"{obj.address_line1}, {obj.area_name}, Nairobi",
        )


class OperationsNurseSerializer(serializers.ModelSerializer):
    user_id = serializers.UUIDField(source="user.id", read_only=True)
    full_name = serializers.CharField(source="user.full_name", read_only=True)
    email = serializers.EmailField(source="user.email", read_only=True)
    phone = serializers.CharField(source="user.phone", read_only=True)
    account_active = serializers.BooleanField(source="user.is_active", read_only=True)
    mfa_enabled = serializers.BooleanField(source="user.mfa_enabled", read_only=True)
    verified = serializers.BooleanField(read_only=True)
    is_assignable = serializers.BooleanField(read_only=True)
    assignability_reason = serializers.CharField(read_only=True)
    current_license = serializers.SerializerMethodField()
    pending_credentials = serializers.SerializerMethodField()

    class Meta:
        model = NurseProfile
        fields = [
            "id",
            "user_id",
            "full_name",
            "email",
            "phone",
            "account_active",
            "mfa_enabled",
            "registration_number",
            "license_expiry",
            "specialities",
            "is_accepting_visits",
            "verified",
            "verified_at",
            "verification_note",
            "is_assignable",
            "assignability_reason",
            "current_license",
            "pending_credentials",
        ]

    def get_current_license(self, obj) -> dict | None:
        license_record = obj.current_license
        if license_record is None:
            return None
        return {
            "title": license_record.title,
            "reference_number": license_record.reference_number,
            "expires_on": license_record.expires_on,
        }

    def get_pending_credentials(self, obj) -> int:
        return sum(1 for credential in obj.credentials.all() if credential.status == "pending")


class NurseCredentialAdminSerializer(serializers.ModelSerializer):
    kind_label = serializers.CharField(source="get_kind_display", read_only=True)
    status_label = serializers.CharField(source="get_status_display", read_only=True)
    nurse_name = serializers.CharField(source="profile.user.full_name", read_only=True)
    nurse_email = serializers.CharField(source="profile.user.email", read_only=True)
    profile_id = serializers.UUIDField(read_only=True)
    is_current = serializers.BooleanField(read_only=True)

    class Meta:
        model = NurseCredential
        fields = [
            "id",
            "profile_id",
            "nurse_name",
            "nurse_email",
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
        ]
        read_only_fields = fields


class NurseAvailabilityAdminSerializer(serializers.Serializer):
    id = serializers.UUIDField()
    weekday = serializers.IntegerField()
    start_time = serializers.SerializerMethodField()
    end_time = serializers.SerializerMethodField()

    def get_start_time(self, obj) -> str:
        return obj.start_time.strftime("%H:%M")

    def get_end_time(self, obj) -> str:
        return obj.end_time.strftime("%H:%M")


class NurseTimeOffAdminSerializer(serializers.Serializer):
    id = serializers.UUIDField()
    start_date = serializers.DateField()
    end_date = serializers.DateField()
    reason = serializers.CharField()


class OperationsDocumentSerializer(serializers.ModelSerializer):
    credential_title = serializers.CharField(
        source="credential.title", read_only=True, default=None
    )
    download_path = serializers.SerializerMethodField()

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

    def get_download_path(self, obj):
        return f"/api/v1/operations/documents/{obj.pk}/download"


class NurseProfileAdminDetailSerializer(OperationsNurseSerializer):
    credentials = NurseCredentialAdminSerializer(many=True, read_only=True)
    documents = OperationsDocumentSerializer(many=True, read_only=True)
    availability = NurseAvailabilityAdminSerializer(many=True, read_only=True)
    time_off = NurseTimeOffAdminSerializer(many=True, read_only=True)
    qualifications = serializers.CharField(read_only=True)
    bio = serializers.CharField(read_only=True)
    years_experience = serializers.IntegerField(read_only=True, allow_null=True)

    class Meta(OperationsNurseSerializer.Meta):
        fields = OperationsNurseSerializer.Meta.fields + [
            "qualifications",
            "bio",
            "years_experience",
            "credentials",
            "documents",
            "availability",
            "time_off",
        ]


class CredentialReviewSerializer(serializers.Serializer):
    note = serializers.CharField(max_length=500, required=False, allow_blank=True, default="")


class NurseVerificationSerializer(serializers.Serializer):
    note = serializers.CharField(max_length=500, required=False, allow_blank=True, default="")


class AccountStatusSerializer(serializers.Serializer):
    reason = serializers.CharField(max_length=300, required=False, allow_blank=True, default="")


class AssignAppointmentSerializer(serializers.Serializer):
    nurse_id = serializers.UUIDField()


class CancelByBusinessSerializer(serializers.Serializer):
    reason = serializers.CharField(min_length=5, max_length=300)


class RescheduleAppointmentSerializer(serializers.Serializer):
    scheduled_date = serializers.DateField()
    time_window = serializers.ChoiceField(choices=TIME_WINDOW_CHOICES)


class AdminServiceSerializer(serializers.ModelSerializer):
    category_label = serializers.CharField(source="get_category_display", read_only=True)
    booking_count = serializers.IntegerField(read_only=True)

    class Meta:
        model = Service
        fields = [
            "id",
            "name",
            "slug",
            "category",
            "category_label",
            "summary",
            "description",
            "duration_minutes",
            "price_kes",
            "preparation",
            "clinical_scope",
            "is_active",
            "sort_order",
            "booking_count",
            "updated_at",
        ]
        read_only_fields = ["id", "slug", "category_label", "booking_count", "updated_at"]

    def validate_price_kes(self, value: Decimal) -> Decimal:
        if value <= 0:
            raise serializers.ValidationError("Enter a price above zero.")
        if value > Decimal("1000000"):
            raise serializers.ValidationError("Enter a price below KES 1,000,000.")
        return value

    def validate_duration_minutes(self, value: int) -> int:
        if value < 15 or value > 480:
            raise serializers.ValidationError("Choose a duration between 15 and 480 minutes.")
        return value


class AdminServiceAreaSerializer(serializers.ModelSerializer):
    booking_count = serializers.IntegerField(read_only=True)
    has_coverage_zone = serializers.BooleanField(read_only=True)

    class Meta:
        model = ServiceArea
        fields = [
            "id",
            "name",
            "sub_county",
            "delivery_fee_kes",
            "latitude",
            "longitude",
            "radius_km",
            "has_coverage_zone",
            "is_active",
            "notes",
            "booking_count",
            "updated_at",
        ]
        read_only_fields = ["id", "booking_count", "has_coverage_zone", "updated_at"]

    def validate_delivery_fee_kes(self, value: Decimal) -> Decimal:
        if value < 0:
            raise serializers.ValidationError("The fee cannot be negative.")
        if value > Decimal("100000"):
            raise serializers.ValidationError("Enter a fee below KES 100,000.")
        return value

    def validate(self, attrs):
        latitude = attrs.get("latitude", getattr(self.instance, "latitude", None))
        longitude = attrs.get("longitude", getattr(self.instance, "longitude", None))
        radius = attrs.get("radius_km", getattr(self.instance, "radius_km", 0))
        if (latitude is None) != (longitude is None):
            raise serializers.ValidationError(
                {"longitude": "Enter both the latitude and the longitude of the area centre."}
            )
        if latitude is not None and not Decimal("-90") <= latitude <= Decimal("90"):
            raise serializers.ValidationError({"latitude": "Latitude must be between -90 and 90."})
        if longitude is not None and not Decimal("-180") <= longitude <= Decimal("180"):
            raise serializers.ValidationError({"longitude": "Longitude must be between -180 and 180."})
        if radius < 0 or radius > Decimal("100"):
            raise serializers.ValidationError({"radius_km": "Use a radius between 0 and 100 km."})
        if radius > 0 and latitude is None:
            raise serializers.ValidationError(
                {"latitude": "Set the area centre before setting a coverage radius."}
            )
        return attrs


class ComplaintSerializer(serializers.ModelSerializer):
    category_label = serializers.CharField(source="get_category_display", read_only=True)
    status_label = serializers.CharField(source="get_status_display", read_only=True)
    appointment_reference = serializers.SerializerMethodField()

    class Meta:
        model = Complaint
        fields = [
            "id",
            "reference",
            "raised_by_name",
            "raised_by_email",
            "raised_by_phone",
            "appointment",
            "appointment_reference",
            "category",
            "category_label",
            "subject",
            "details",
            "status",
            "status_label",
            "resolution_note",
            "resolved_at",
            "created_at",
            "updated_at",
        ]
        read_only_fields = [
            "id",
            "reference",
            "category_label",
            "status_label",
            "resolution_note",
            "resolved_at",
            "created_at",
            "updated_at",
        ]

    def get_appointment_reference(self, obj) -> str | None:
        return obj.appointment.reference if obj.appointment_id else None


class ComplaintCreateSerializer(serializers.Serializer):
    raised_by_name = serializers.CharField(max_length=120)
    raised_by_email = serializers.EmailField(required=False, allow_blank=True, default="")
    raised_by_phone = serializers.CharField(max_length=20, required=False, allow_blank=True, default="")
    category = serializers.ChoiceField(choices=ComplaintCategory.choices)
    subject = serializers.CharField(min_length=5, max_length=160)
    details = serializers.CharField(min_length=10, max_length=4000)
    appointment_reference = serializers.CharField(
        max_length=24, required=False, allow_blank=True, default=""
    )

    def validate(self, attrs):
        reference = attrs.get("appointment_reference", "").strip()
        appointment = None
        if reference:
            appointment = Appointment.objects.filter(reference=reference).first()
            if appointment is None:
                raise serializers.ValidationError(
                    {"appointment_reference": "No appointment has this reference."}
                )
        attrs["appointment"] = appointment
        return attrs


class ComplaintStatusSerializer(serializers.Serializer):
    status = serializers.ChoiceField(choices=ComplaintStatus.choices)
    note = serializers.CharField(max_length=2000, required=False, allow_blank=True, default="")


class PaymentSerializer(serializers.ModelSerializer):
    method_label = serializers.CharField(source="get_method_display", read_only=True)
    status_label = serializers.CharField(source="get_status_display", read_only=True)
    appointment_reference = serializers.CharField(source="appointment.reference", read_only=True)
    recipient_name = serializers.CharField(
        source="appointment.recipient.full_name", read_only=True
    )
    service_name = serializers.CharField(source="appointment.service_name", read_only=True)
    recorded_by_name = serializers.SerializerMethodField()

    class Meta:
        model = Payment
        fields = [
            "id",
            "reference",
            "appointment",
            "appointment_reference",
            "recipient_name",
            "service_name",
            "amount_kes",
            "method",
            "method_label",
            "receipt_number",
            "received_on",
            "status",
            "status_label",
            "refunded_amount_kes",
            "refund_reason",
            "refunded_at",
            "recorded_by_name",
            "created_at",
        ]
        read_only_fields = [
            "id",
            "reference",
            "appointment",
            "appointment_reference",
            "recipient_name",
            "service_name",
            "status",
            "status_label",
            "refunded_amount_kes",
            "refund_reason",
            "refunded_at",
            "recorded_by_name",
            "created_at",
        ]

    def get_recorded_by_name(self, obj) -> str | None:
        return obj.recorded_by.full_name if obj.recorded_by else None


class PaymentCreateSerializer(serializers.Serializer):
    appointment_reference = serializers.CharField(max_length=24)
    amount_kes = serializers.DecimalField(max_digits=10, decimal_places=2, min_value=Decimal("1"))
    method = serializers.ChoiceField(choices=PaymentMethod.choices)
    receipt_number = serializers.CharField(
        max_length=64, required=False, allow_blank=True, default=""
    )
    received_on = serializers.DateField(required=False)

    def validate_appointment_reference(self, value: str) -> str:
        appointment = Appointment.objects.filter(reference=value).first()
        if appointment is None:
            raise serializers.ValidationError("No appointment has this reference.")
        self._appointment = appointment
        return value

    def validate_received_on(self, value):
        from django.utils import timezone

        if value > timezone.localdate():
            raise serializers.ValidationError("The date cannot be in the future.")
        return value

    def validate(self, attrs):
        attrs["appointment"] = self._appointment
        return attrs


class RefundSerializer(serializers.Serializer):
    amount_kes = serializers.DecimalField(max_digits=10, decimal_places=2)
    reason = serializers.CharField(min_length=5, max_length=300)


class ReportsSerializer(serializers.Serializer):
    """Documentation shape for the operations summary. Values are built in the view."""

    appointments = serializers.DictField()
    nurses = serializers.DictField()
    complaints = serializers.DictField()
    money = serializers.DictField()
    areas = serializers.ListField()
    nurse_load = serializers.ListField()
    generated_at = serializers.DateTimeField()


class CustomerSerializer(serializers.Serializer):
    id = serializers.UUIDField()
    full_name = serializers.CharField()
    email = serializers.EmailField()
    phone = serializers.CharField()
    is_active = serializers.BooleanField()
    mfa_enabled = serializers.BooleanField()
    date_joined = serializers.DateTimeField()
    appointment_count = serializers.IntegerField()
    completed_count = serializers.IntegerField()
    recipient_count = serializers.IntegerField()
    last_appointment_on = serializers.DateField(allow_null=True)
    total_spent_kes = serializers.DecimalField(max_digits=12, decimal_places=2)


class PaymentStatusSummarySerializer(serializers.Serializer):
    recorded_kes = serializers.DecimalField(max_digits=12, decimal_places=2)
    refunded_kes = serializers.DecimalField(max_digits=12, decimal_places=2)
    outstanding_kes = serializers.DecimalField(max_digits=12, decimal_places=2)


__all__ = [
    "AccountStatusSerializer",
    "AdminServiceAreaSerializer",
    "AdminServiceSerializer",
    "AssignAppointmentSerializer",
    "CancelByBusinessSerializer",
    "ComplaintCreateSerializer",
    "ComplaintSerializer",
    "ComplaintStatusSerializer",
    "CredentialReviewSerializer",
    "CustomerSerializer",
    "NurseCredentialAdminSerializer",
    "NurseProfileAdminDetailSerializer",
    "NurseVerificationSerializer",
    "OperationsAppointmentSerializer",
    "OperationsNurseSerializer",
    "PaymentCreateSerializer",
    "PaymentSerializer",
    "PaymentStatus",
    "RefundSerializer",
    "ReportsSerializer",
    "RescheduleAppointmentSerializer",
]
