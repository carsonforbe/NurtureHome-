from decimal import Decimal

from rest_framework import serializers

from .models import GatewayTransaction, RefundRequest


class GatewayTransactionSerializer(serializers.ModelSerializer):
    status_label = serializers.CharField(source="get_status_display", read_only=True)
    appointment_reference = serializers.CharField(source="appointment.reference", read_only=True)
    service_name = serializers.CharField(source="appointment.service_name", read_only=True)
    recipient_name = serializers.CharField(source="appointment.recipient.full_name", read_only=True)
    owner_name = serializers.CharField(source="appointment.owner.full_name", read_only=True)
    payer_email = serializers.EmailField(source="email", read_only=True)
    outstanding_kes = serializers.SerializerMethodField()
    is_paid = serializers.BooleanField(read_only=True)
    refund_count = serializers.SerializerMethodField()

    class Meta:
        model = GatewayTransaction
        fields = [
            "id",
            "reference",
            "provider",
            "provider_payment_id",
            "appointment_reference",
            "service_name",
            "recipient_name",
            "owner_name",
            "payer_email",
            "payer_phone",
            "amount_kes",
            "currency",
            "status",
            "status_label",
            "receipt",
            "channel",
            "gateway_response",
            "failure_reason",
            "authorization_url",
            "refunded_amount_kes",
            "outstanding_kes",
            "is_paid",
            "refund_count",
            "initiated_at",
            "paid_at",
            "last_checked_at",
            "updated_at",
        ]
        read_only_fields = fields

    def get_outstanding_kes(self, obj) -> str:
        return f"{obj.outstanding_kes:.2f}"

    def get_refund_count(self, obj) -> int:
        return len(obj.refunds.all())


class InitializePaymentSerializer(serializers.Serializer):
    appointment_reference = serializers.CharField(max_length=24)


class RefundTransactionSerializer(serializers.Serializer):
    amount_kes = serializers.DecimalField(
        max_digits=10, decimal_places=2, min_value=Decimal("1")
    )
    reason = serializers.CharField(min_length=5, max_length=300)


class RefundRequestSerializer(serializers.ModelSerializer):
    status_label = serializers.CharField(source="get_status_display", read_only=True)

    class Meta:
        model = RefundRequest
        fields = [
            "id",
            "amount_kes",
            "reason",
            "status",
            "status_label",
            "provider_status",
            "provider_reference",
            "failure_reason",
            "created_at",
            "processed_at",
        ]
        read_only_fields = fields
