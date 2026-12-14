from django.db import transaction
from django.utils import timezone
from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.permissions import IsPatient
from apps.core.api_errors import BusinessError
from apps.messaging.events import queue_appointment_message
from apps.messaging.models import MessageKind
from apps.notifications.models import NotificationKind
from apps.notifications.services import notify

from .models import Appointment, AppointmentStatus
from .serializers import (
    AppointmentCreateSerializer,
    AppointmentSerializer,
    AvailabilityQuerySerializer,
    CancelAppointmentSerializer,
)
from .services import availability


class AvailabilityView(APIView):
    permission_classes = [IsPatient]
    serializer_class = AvailabilityQuerySerializer

    def get(self, request):
        query = AvailabilityQuerySerializer(data=request.query_params)
        query.is_valid(raise_exception=True)
        data = availability(query.validated_data.get("date_from"), query.validated_data.get("date_to"))
        return Response(data)


class AppointmentListCreateView(APIView):
    permission_classes = [IsPatient]
    serializer_class = AppointmentCreateSerializer

    def get(self, request):
        queryset = Appointment.objects.filter(owner=request.user).select_related(
            "service", "area", "recipient", "assigned_nurse", "visit"
        )
        status_filter = request.query_params.get("status")
        if status_filter:
            queryset = queryset.filter(status=status_filter)
        serializer = AppointmentSerializer(queryset, many=True)
        return Response(serializer.data)

    def post(self, request):
        serializer = AppointmentCreateSerializer(data=request.data, context={"request": request})
        serializer.is_valid(raise_exception=True)
        appointment = serializer.save()
        return Response(
            AppointmentSerializer(appointment).data, status=status.HTTP_201_CREATED
        )


class AppointmentDetailView(APIView):
    permission_classes = [IsPatient]
    serializer_class = AppointmentSerializer

    def get_object(self, request, reference):
        appointment = (
            Appointment.objects.filter(reference=reference, owner=request.user)
            .select_related("service", "area", "recipient", "assigned_nurse", "visit")
            .first()
        )
        if appointment is None:
            raise BusinessError("Appointment not found.", code="appointment_not_found", status_code=404)
        return appointment

    def get(self, request, reference):
        return Response(AppointmentSerializer(self.get_object(request, reference)).data)


class CancelAppointmentView(APIView):
    permission_classes = [IsPatient]
    serializer_class = CancelAppointmentSerializer

    def post(self, request, reference):
        serializer = CancelAppointmentSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        with transaction.atomic():
            appointment = (
                Appointment.objects.select_for_update()
                .filter(reference=reference, owner=request.user)
                .first()
            )
            if appointment is None:
                raise BusinessError(
                    "Appointment not found.", code="appointment_not_found", status_code=404
                )
            if appointment.status not in (
                AppointmentStatus.REQUESTED,
                AppointmentStatus.CONFIRMED,
            ):
                raise BusinessError(
                    "This appointment can no longer be cancelled.",
                    code="appointment_not_cancellable",
                    status_code=409,
                )
            appointment.status = AppointmentStatus.CANCELLED_BY_PATIENT
            appointment.cancellation_reason = serializer.validated_data.get("reason", "").strip()
            appointment.cancelled_at = timezone.now()
            appointment.save(
                update_fields=["status", "cancellation_reason", "cancelled_at", "updated_at"]
            )
        notify(
            user=request.user,
            kind=NotificationKind.APPOINTMENT_CANCELLED,
            title="Visit cancelled",
            body=f"You cancelled visit {appointment.reference}. The office has been told.",
            link="/app/appointments",
        )
        if appointment.assigned_nurse_id:
            notify(
                user=appointment.assigned_nurse,
                kind=NotificationKind.APPOINTMENT_CANCELLED,
                title="Visit cancelled by the family",
                body=f"Visit {appointment.reference} was cancelled. Do not travel.",
                link="/app/nurse/visits",
            )
        queue_appointment_message(
            appointment, MessageKind.BOOKING_CANCELLED, reason="You cancelled this visit."
        )
        return Response(AppointmentSerializer(appointment).data)
