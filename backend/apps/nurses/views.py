from datetime import timedelta

from django.db import transaction
from django.utils import timezone
from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import extend_schema
from rest_framework import status
from rest_framework.parsers import FormParser, MultiPartParser
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.permissions import IsNurse
from apps.audit.services import record as audit_record
from apps.core.api_errors import BusinessError

from .documents import delete_document, file_response, read_document, store_upload
from .models import (
    CredentialStatus,
    NurseAvailability,
    NurseCredential,
    NurseDocument,
    NurseProfile,
    NurseTimeOff,
)
from .serializers import (
    AvailabilityUpdateSerializer,
    NurseCredentialSerializer,
    NurseDocumentSerializer,
    NurseDocumentUploadSerializer,
    NurseProfileSerializer,
    NurseScheduleResponseSerializer,
    NurseTimeOffSerializer,
)


def profile_for(request) -> NurseProfile:
    profile, _ = NurseProfile.objects.get_or_create(user=request.user)
    return profile


class NurseProfileView(APIView):
    permission_classes = [IsNurse]
    serializer_class = NurseProfileSerializer

    def get(self, request):
        return Response(NurseProfileSerializer(profile_for(request)).data)

    def patch(self, request):
        profile = profile_for(request)
        serializer = NurseProfileSerializer(profile, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        audit_record(
            action="nurse.profile_updated",
            request=request,
            target_type="nurse_profile",
            target_id=str(profile.pk),
        )
        return Response(serializer.data)


class NurseCredentialListView(APIView):
    permission_classes = [IsNurse]
    serializer_class = NurseCredentialSerializer

    def get(self, request):
        profile = profile_for(request)
        return Response(NurseCredentialSerializer(profile.credentials.all(), many=True).data)

    def post(self, request):
        profile = profile_for(request)
        serializer = NurseCredentialSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        credential = serializer.save(profile=profile)
        audit_record(
            action="nurse.credential_submitted",
            request=request,
            target_type="nurse_credential",
            target_id=str(credential.pk),
            metadata={"kind": credential.kind},
        )
        return Response(
            NurseCredentialSerializer(credential).data, status=status.HTTP_201_CREATED
        )


class NurseCredentialDetailView(APIView):
    permission_classes = [IsNurse]
    serializer_class = NurseCredentialSerializer

    def get_object(self, request, credential_id):
        credential = NurseCredential.objects.filter(
            pk=credential_id, profile__user=request.user
        ).first()
        if credential is None:
            raise BusinessError("Credential not found.", code="credential_not_found", status_code=404)
        return credential

    def get(self, request, credential_id):
        return Response(NurseCredentialSerializer(self.get_object(request, credential_id)).data)

    def patch(self, request, credential_id):
        credential = self.get_object(request, credential_id)
        serializer = NurseCredentialSerializer(credential, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(serializer.data)

    def delete(self, request, credential_id):
        credential = self.get_object(request, credential_id)
        if credential.status == CredentialStatus.VERIFIED:
            raise BusinessError(
                "A verified credential cannot be removed. Contact an administrator.",
                code="credential_locked",
                status_code=409,
            )
        credential.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)


class NurseDocumentListView(APIView):
    """Encrypted credential files for the signed-in nurse."""

    permission_classes = [IsNurse]
    parser_classes = [MultiPartParser, FormParser]
    serializer_class = NurseDocumentSerializer

    def get(self, request):
        profile = profile_for(request)
        documents = profile.documents.select_related("credential")
        return Response(NurseDocumentSerializer(documents, many=True).data)

    def post(self, request):
        profile = profile_for(request)
        serializer = NurseDocumentUploadSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        credential = None
        credential_id = serializer.validated_data.get("credential_id")
        if credential_id:
            credential = NurseCredential.objects.filter(
                pk=credential_id, profile=profile
            ).first()
            if credential is None:
                raise BusinessError("Credential not found.", code="credential_not_found")
        document = store_upload(
            profile=profile,
            upload=serializer.validated_data["file"],
            credential=credential,
        )
        audit_record(
            action="document.uploaded",
            request=request,
            target_type="nurse_document",
            target_id=str(document.pk),
            metadata={"content_type": document.content_type, "bytes": document.size_bytes},
        )
        return Response(
            NurseDocumentSerializer(document).data, status=status.HTTP_201_CREATED
        )


class NurseDocumentDownloadView(APIView):
    permission_classes = [IsNurse]

    @extend_schema(responses={(200, "application/octet-stream"): OpenApiTypes.BINARY})
    def get(self, request, document_id):
        document = (
            NurseDocument.objects.filter(pk=document_id, profile__user=request.user)
            .select_related("credential")
            .first()
        )
        if document is None:
            raise BusinessError("Document not found.", code="document_not_found", status_code=404)
        data = read_document(document)
        audit_record(
            action="document.downloaded",
            request=request,
            target_type="nurse_document",
            target_id=str(document.pk),
        )
        return file_response(document, data)


class NurseDocumentDetailView(APIView):
    permission_classes = [IsNurse]
    serializer_class = NurseDocumentSerializer

    def delete(self, request, document_id):
        document = (
            NurseDocument.objects.filter(pk=document_id, profile__user=request.user)
            .select_related("credential")
            .first()
        )
        if document is None:
            raise BusinessError("Document not found.", code="document_not_found", status_code=404)
        if document.credential_id and document.credential.status == CredentialStatus.VERIFIED:
            raise BusinessError(
                "A document attached to a verified credential cannot be removed.",
                code="document_locked",
                status_code=409,
            )
        delete_document(document)
        audit_record(
            action="document.deleted",
            request=request,
            target_type="nurse_document",
            target_id=str(document_id),
        )
        return Response(status=status.HTTP_204_NO_CONTENT)


class NurseAvailabilityView(APIView):
    permission_classes = [IsNurse]
    serializer_class = AvailabilityUpdateSerializer

    def get(self, request):
        profile = profile_for(request)
        return Response(
            [
                {
                    "id": str(slot.pk),
                    "weekday": slot.weekday,
                    "start_time": slot.start_time.strftime("%H:%M"),
                    "end_time": slot.end_time.strftime("%H:%M"),
                }
                for slot in profile.availability.all()
            ]
        )

    def put(self, request):
        profile = profile_for(request)
        serializer = AvailabilityUpdateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        with transaction.atomic():
            profile.availability.all().delete()
            NurseAvailability.objects.bulk_create(
                [
                    NurseAvailability(
                        profile=profile,
                        weekday=slot["weekday"],
                        start_time=slot["start_time"],
                        end_time=slot["end_time"],
                    )
                    for slot in serializer.validated_data["slots"]
                ]
            )
        audit_record(
            action="nurse.availability_updated",
            request=request,
            target_type="nurse_profile",
            target_id=str(profile.pk),
            metadata={"slots": len(serializer.validated_data["slots"])},
        )
        return Response(
            [
                {
                    "id": str(slot.pk),
                    "weekday": slot.weekday,
                    "start_time": slot.start_time.strftime("%H:%M"),
                    "end_time": slot.end_time.strftime("%H:%M"),
                }
                for slot in profile.availability.all()
            ]
        )


class NurseTimeOffListView(APIView):
    permission_classes = [IsNurse]
    serializer_class = NurseTimeOffSerializer

    def get(self, request):
        profile = profile_for(request)
        return Response(NurseTimeOffSerializer(profile.time_off.all(), many=True).data)

    def post(self, request):
        profile = profile_for(request)
        serializer = NurseTimeOffSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        leave = serializer.save(profile=profile)
        audit_record(
            action="nurse.time_off_added",
            request=request,
            target_type="nurse_time_off",
            target_id=str(leave.pk),
            metadata={"start_date": leave.start_date.isoformat(), "end_date": leave.end_date.isoformat()},
        )
        return Response(
            NurseTimeOffSerializer(leave).data, status=status.HTTP_201_CREATED
        )


class NurseTimeOffDetailView(APIView):
    permission_classes = [IsNurse]
    serializer_class = NurseTimeOffSerializer

    def delete(self, request, time_off_id):
        leave = NurseTimeOff.objects.filter(pk=time_off_id, profile__user=request.user).first()
        if leave is None:
            raise BusinessError("Time off not found.", code="time_off_not_found", status_code=404)
        leave.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)


class NurseScheduleView(APIView):
    permission_classes = [IsNurse]
    serializer_class = NurseScheduleResponseSerializer

    def get(self, request):
        from apps.visits.serializers import NurseScheduleVisitSerializer

        today = timezone.localdate()
        try:
            date_from = (
                timezone.datetime.strptime(request.query_params["date_from"], "%Y-%m-%d").date()
                if request.query_params.get("date_from")
                else today
            )
            date_to = (
                timezone.datetime.strptime(request.query_params["date_to"], "%Y-%m-%d").date()
                if request.query_params.get("date_to")
                else today + timedelta(days=6)
            )
        except ValueError:
            raise BusinessError("Enter dates as YYYY-MM-DD.", code="invalid_date")
        if date_to < date_from:
            raise BusinessError("The end date must be after the start date.", code="invalid_date_range")
        if (date_to - date_from).days > 31:
            raise BusinessError("Choose 31 days or less.", code="date_range_too_long")
        profile = profile_for(request)
        from apps.visits.models import Visit

        visits = (
            Visit.objects.filter(
                nurse=request.user,
                appointment__scheduled_date__gte=date_from,
                appointment__scheduled_date__lte=date_to,
            )
            .select_related("appointment", "appointment__recipient", "appointment__area")
            .order_by("appointment__scheduled_date", "appointment__time_window")
        )
        return Response(
            {
                "date_from": date_from.isoformat(),
                "date_to": date_to.isoformat(),
                "profile": NurseProfileSerializer(profile).data,
                "availability": [
                    {
                        "id": str(slot.pk),
                        "weekday": slot.weekday,
                        "start_time": slot.start_time.strftime("%H:%M"),
                        "end_time": slot.end_time.strftime("%H:%M"),
                    }
                    for slot in profile.availability.all()
                ],
                "time_off": NurseTimeOffSerializer(profile.time_off.all(), many=True).data,
                "visits": NurseScheduleVisitSerializer(visits, many=True).data,
            }
        )
