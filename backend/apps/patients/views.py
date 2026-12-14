from django.db.models import ProtectedError
from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.permissions import IsPatient
from apps.core.api_errors import BusinessError
from apps.core.serializers import EmptySerializer

from .models import CareRecipient, ensure_patient_profile
from .serializers import CareRecipientSerializer, PatientProfileSerializer


class PatientProfileView(APIView):
    permission_classes = [IsPatient]
    serializer_class = PatientProfileSerializer

    def get(self, request):
        profile, _ = ensure_patient_profile(request.user)
        return Response(PatientProfileSerializer(profile).data)

    def patch(self, request):
        profile, _ = ensure_patient_profile(request.user)
        serializer = PatientProfileSerializer(profile, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(serializer.data)


class CareRecipientListView(APIView):
    permission_classes = [IsPatient]
    serializer_class = CareRecipientSerializer

    def get(self, request):
        ensure_patient_profile(request.user)
        recipients = CareRecipient.objects.filter(owner=request.user)
        return Response(CareRecipientSerializer(recipients, many=True).data)

    def post(self, request):
        serializer = CareRecipientSerializer(data=request.data, context={"request": request})
        serializer.is_valid(raise_exception=True)
        recipient = serializer.save()
        return Response(CareRecipientSerializer(recipient).data, status=status.HTTP_201_CREATED)


class CareRecipientDetailView(APIView):
    permission_classes = [IsPatient]
    serializer_class = CareRecipientSerializer

    def get_object(self, request, recipient_id):
        recipient = CareRecipient.objects.filter(pk=recipient_id, owner=request.user).first()
        if recipient is None:
            raise BusinessError("Care recipient not found.", code="recipient_not_found", status_code=404)
        return recipient

    def get(self, request, recipient_id):
        return Response(CareRecipientSerializer(self.get_object(request, recipient_id)).data)

    def patch(self, request, recipient_id):
        recipient = self.get_object(request, recipient_id)
        serializer = CareRecipientSerializer(
            recipient, data=request.data, partial=True, context={"request": request}
        )
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(serializer.data)

    def delete(self, request, recipient_id):
        recipient = self.get_object(request, recipient_id)
        if recipient.is_self:
            raise BusinessError(
                "You cannot remove your own care record.", code="self_recipient_required"
            )
        try:
            recipient.delete()
        except ProtectedError as exc:
            raise BusinessError(
                "This person has appointments on record. Keep them for your care history.",
                code="recipient_has_appointments",
            ) from exc
        return Response(status=status.HTTP_204_NO_CONTENT)


__all__ = [
    "CareRecipientDetailView",
    "CareRecipientListView",
    "EmptySerializer",
    "PatientProfileView",
]
