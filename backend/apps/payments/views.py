import json
import logging

from django.http import JsonResponse
from rest_framework import status
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.permissions import IsPatient
from apps.bookings.models import Appointment
from apps.core.api_errors import BusinessError

from . import services
from .models import GatewayTransaction
from .serializers import GatewayTransactionSerializer, InitializePaymentSerializer

logger = logging.getLogger("apps.payments")


def _not_found(detail: str, code: str):
    return BusinessError(detail, code=code, status_code=404)


class InitializePaymentView(APIView):
    """Start an M-Pesa prompt for the signed-in patient's own appointment."""

    permission_classes = [IsPatient]
    serializer_class = InitializePaymentSerializer

    def post(self, request):
        serializer = InitializePaymentSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        reference = serializer.validated_data["appointment_reference"].strip()
        appointment = Appointment.objects.filter(reference=reference, owner=request.user).first()
        if appointment is None:
            raise _not_found("Appointment not found.", "appointment_not_found")
        gateway = services.initialize_for_appointment(
            appointment=appointment, user=request.user, request=request
        )
        return Response(GatewayTransactionSerializer(gateway).data, status=status.HTTP_201_CREATED)


class MyPaymentListView(APIView):
    permission_classes = [IsPatient]
    serializer_class = GatewayTransactionSerializer

    def get(self, request):
        queryset = (
            GatewayTransaction.objects.filter(appointment__owner=request.user)
            .select_related("appointment", "appointment__recipient")
            .prefetch_related("refunds")
        )
        appointment = request.query_params.get("appointment")
        if appointment:
            queryset = queryset.filter(appointment__reference=appointment)
        return Response(GatewayTransactionSerializer(queryset[:100], many=True).data)


class MyPaymentDetailView(APIView):
    permission_classes = [IsPatient]
    serializer_class = GatewayTransactionSerializer

    def _transaction(self, request, reference):
        gateway = (
            GatewayTransaction.objects.filter(
                reference=reference, appointment__owner=request.user
            )
            .select_related("appointment", "appointment__recipient")
            .prefetch_related("refunds")
            .first()
        )
        if gateway is None:
            raise _not_found("Payment not found.", "payment_not_found")
        return gateway

    def get(self, request, reference):
        return Response(GatewayTransactionSerializer(self._transaction(request, reference)).data)


class VerifyPaymentView(APIView):
    """Ask PesaCore for the truth about this payment, then store it."""

    permission_classes = [IsPatient]
    serializer_class = GatewayTransactionSerializer

    def post(self, request, reference):
        gateway = (
            GatewayTransaction.objects.filter(
                reference=reference, appointment__owner=request.user
            )
            .select_related("appointment", "appointment__recipient")
            .prefetch_related("refunds")
            .first()
        )
        if gateway is None:
            raise _not_found("Payment not found.", "payment_not_found")
        gateway = services.verify_transaction(
            transaction=gateway, actor=request.user, request=request
        )
        gateway = (
            GatewayTransaction.objects.select_related("appointment", "appointment__recipient")
            .prefetch_related("refunds")
            .get(pk=gateway.pk)
        )
        return Response(GatewayTransactionSerializer(gateway).data)


def _record(transaction: GatewayTransaction | None, outcome: str) -> JsonResponse:
    return JsonResponse(
        {"status": "ok", "outcome": outcome if transaction else "ignored"}, status=200
    )


class PesacoreWebhookView(APIView):
    """Receives PesaCore events. The HMAC signature is the only credential."""

    authentication_classes = []
    permission_classes = [AllowAny]
    throttle_classes = []
    serializer_class = GatewayTransactionSerializer

    def post(self, request):
        raw_body = request.body
        signature = request.headers.get("X-MK-Signature", "")
        try:
            payload = json.loads(raw_body or b"{}")
        except ValueError:
            return JsonResponse({"status": "invalid_payload"}, status=400)
        if not isinstance(payload, dict):
            return JsonResponse({"status": "invalid_payload"}, status=400)

        event, accepted = services.handle_webhook(
            raw_body=raw_body, signature=signature, payload=payload
        )
        if not accepted:
            logger.warning("Rejected PesaCore webhook with a bad signature.")
            return JsonResponse({"status": "invalid_signature"}, status=401)
        return JsonResponse(
            {"status": "ok", "outcome": event.outcome if event else "ignored"},
            status=200,
        )
