import json

from django.http import HttpResponse
from django.utils import timezone
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.permissions import IsAdmin
from apps.audit.services import record as audit_record
from apps.core.api_errors import BusinessError

from .export import build_export
from .models import DataSubjectRequest
from .serializers import (
    AnswerDataSubjectRequestSerializer,
    CreateDataSubjectRequestSerializer,
    DataSubjectRequestSerializer,
)
from .services import answer_request, create_request


class MyDataRequestView(APIView):
    """A signed-in person asks for a copy, a correction or an erasure."""

    permission_classes = [IsAuthenticated]
    serializer_class = DataSubjectRequestSerializer

    def get(self, request):
        rows = DataSubjectRequest.objects.filter(user=request.user).select_related("user")
        return Response(DataSubjectRequestSerializer(rows[:50], many=True).data)

    def post(self, request):
        serializer = CreateDataSubjectRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        row = create_request(
            user=request.user,
            request_type=serializer.validated_data["request_type"],
            details=serializer.validated_data.get("details", ""),
            request=request,
        )
        return Response(DataSubjectRequestSerializer(row).data, status=201)


class MyDataExportView(APIView):
    """Download a machine-readable copy of the signed-in account's data."""

    permission_classes = [IsAuthenticated]
    serializer_class = DataSubjectRequestSerializer

    def get(self, request):
        payload = build_export(request.user)
        audit_record(
            action="privacy.data_exported",
            request=request,
            actor=request.user,
            target_type="user",
            target_id=str(request.user.pk),
            metadata={"format": "json"},
        )
        stamp = timezone.localdate().strftime("%Y%m%d")
        response = HttpResponse(
            json.dumps(payload, indent=2, ensure_ascii=False),
            content_type="application/json",
        )
        response["Content-Disposition"] = (
            f'attachment; filename="nurture-data-{stamp}.json"'
        )
        response["Cache-Control"] = "private, no-store"
        return response


class OperationsDataRequestListView(APIView):
    permission_classes = [IsAdmin]
    serializer_class = DataSubjectRequestSerializer

    def get(self, request):
        rows = DataSubjectRequest.objects.select_related("user", "handled_by")
        status_filter = request.query_params.get("status")
        if status_filter:
            rows = rows.filter(status=status_filter)
        return Response(DataSubjectRequestSerializer(rows[:200], many=True).data)


class OperationsDataRequestAnswerView(APIView):
    permission_classes = [IsAdmin]
    serializer_class = DataSubjectRequestSerializer

    def post(self, request, request_id):
        row = DataSubjectRequest.objects.filter(pk=request_id).first()
        if row is None:
            raise BusinessError(
                "Data request not found.", code="data_request_not_found", status_code=404
            )
        serializer = AnswerDataSubjectRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        row = answer_request(
            row=row,
            status=serializer.validated_data["status"],
            note=serializer.validated_data.get("note", ""),
            actor=request.user,
            request=request,
        )
        return Response(DataSubjectRequestSerializer(row).data)
