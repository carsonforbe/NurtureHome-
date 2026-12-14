from django.db import IntegrityError, transaction
from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.permissions import IsNurse
from apps.audit.services import record as audit_record
from apps.core.api_errors import BusinessError, ConflictError

from .models import OBSERVATION_UNITS, Observation, Visit, VisitConsent
from .serializers import (
    ObservationBatchSerializer,
    ObservationSerializer,
    VisitConsentInputSerializer,
    VisitConsentSerializer,
    VisitDetailSerializer,
    VisitStatusUpdateSerializer,
    VisitUpdateSerializer,
)
from .services import update_visit_status


def visit_for(request, reference: str) -> Visit:
    visit = (
        Visit.objects.filter(nurse=request.user, appointment__reference=reference)
        .select_related(
            "appointment",
            "appointment__recipient",
            "appointment__owner",
            "appointment__area",
            "appointment__service",
        )
        .first()
    )
    if visit is None:
        raise BusinessError("Visit not found.", code="visit_not_found", status_code=404)
    return visit


class NurseVisitListView(APIView):
    permission_classes = [IsNurse]
    serializer_class = VisitDetailSerializer

    def get(self, request):
        from .serializers import NurseScheduleVisitSerializer

        visits = (
            Visit.objects.filter(nurse=request.user)
            .select_related("appointment", "appointment__recipient", "appointment__area")
            .order_by("-appointment__scheduled_date", "appointment__time_window")[:100]
        )
        return Response(NurseScheduleVisitSerializer(visits, many=True).data)


class NurseVisitDetailView(APIView):
    permission_classes = [IsNurse]
    serializer_class = VisitDetailSerializer

    def get(self, request, reference):
        return Response(VisitDetailSerializer(visit_for(request, reference)).data)


class NurseVisitUpdateView(APIView):
    permission_classes = [IsNurse]
    serializer_class = VisitUpdateSerializer

    def patch(self, request, reference):
        visit = visit_for(request, reference)
        if visit.is_finished:
            raise ConflictError("This visit is closed and cannot be changed.", code="visit_closed")
        serializer = VisitUpdateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        for field, value in serializer.validated_data.items():
            setattr(visit, field, value)
        visit.save(update_fields=[*serializer.validated_data.keys(), "updated_at"])
        return Response(VisitDetailSerializer(visit).data)


class NurseVisitStatusView(APIView):
    permission_classes = [IsNurse]
    serializer_class = VisitStatusUpdateSerializer

    def post(self, request, reference):
        visit = visit_for(request, reference)
        serializer = VisitStatusUpdateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        visit = update_visit_status(
            visit=visit,
            status=data["status"],
            actor=request.user,
            request=request,
            summary=data.get("summary"),
            patient_present=data.get("patient_present"),
            missed_reason=data.get("missed_reason", ""),
        )
        return Response(VisitDetailSerializer(visit).data)


class NurseObservationView(APIView):
    permission_classes = [IsNurse]
    serializer_class = ObservationBatchSerializer

    def get(self, request, reference):
        visit = visit_for(request, reference)
        return Response(ObservationSerializer(visit.observations.all(), many=True).data)

    def post(self, request, reference):
        visit = visit_for(request, reference)
        if visit.is_finished:
            raise ConflictError("This visit is closed and cannot be changed.", code="visit_closed")
        serializer = ObservationBatchSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        with transaction.atomic():
            created = Observation.objects.bulk_create(
                [
                    Observation(
                        visit=visit,
                        recorded_by=request.user,
                        kind=item["kind"],
                        value=item.get("value"),
                        unit=OBSERVATION_UNITS[item["kind"]],
                        notes=item.get("notes", "").strip(),
                    )
                    for item in serializer.validated_data["observations"]
                ]
            )
        audit_record(
            action="visit.observations_recorded",
            request=request,
            target_type="visit",
            target_id=str(visit.pk),
            metadata={"reference": visit.appointment.reference, "count": len(created)},
        )
        return Response(
            ObservationSerializer(created, many=True).data, status=status.HTTP_201_CREATED
        )


class NurseConsentView(APIView):
    permission_classes = [IsNurse]
    serializer_class = VisitConsentInputSerializer

    def get(self, request, reference):
        visit = visit_for(request, reference)
        return Response(VisitConsentSerializer(visit.consents.all(), many=True).data)

    def post(self, request, reference):
        visit = visit_for(request, reference)
        if visit.is_finished:
            raise ConflictError("This visit is closed and cannot be changed.", code="visit_closed")
        serializer = VisitConsentInputSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            with transaction.atomic():
                consent = VisitConsent.objects.create(
                    visit=visit,
                    captured_by=request.user,
                    **serializer.validated_data,
                )
        except IntegrityError:
            raise ConflictError(
                "Consent of this type is already recorded for this visit.",
                code="consent_already_recorded",
            )
        audit_record(
            action="visit.consent_recorded",
            request=request,
            target_type="visit",
            target_id=str(visit.pk),
            metadata={
                "reference": visit.appointment.reference,
                "kind": consent.kind,
                "granted": consent.granted,
            },
        )
        return Response(
            VisitConsentSerializer(consent).data, status=status.HTTP_201_CREATED
        )
