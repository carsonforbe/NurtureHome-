import datetime
from decimal import Decimal

from django.db.models import Count, DecimalField, F, Max, OuterRef, Q, Subquery, Sum, Value
from django.db.models.functions import Coalesce
from django.db import transaction
from django.utils import timezone
from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import extend_schema
from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.models import User, UserRole
from apps.accounts.permissions import IsAdmin
from apps.bookings.constants import WINDOW_BY_KEY
from apps.bookings.models import Appointment, AppointmentStatus
from apps.catalogue.models import Service, ServiceArea
from apps.core.api_errors import BusinessError
from apps.core.pagination import paginate
from apps.nurses.documents import file_response, read_document
from apps.nurses.models import (
    CredentialStatus,
    NurseCredential,
    NurseDocument,
    NurseProfile,
)
from apps.payments.models import GatewayTransaction
from apps.payments.serializers import (
    GatewayTransactionSerializer,
    RefundRequestSerializer,
    RefundTransactionSerializer,
)
from apps.payments.services import (
    reconcile_transaction,
    refund_transaction,
)
from apps.nurses.services import assign_appointment
from apps.visits.models import Visit, VisitStatus

from . import services
from .models import Complaint, ComplaintStatus, Payment, PaymentStatus
from .serializers import (
    AccountStatusSerializer,
    AdminServiceAreaSerializer,
    AdminServiceSerializer,
    AssignAppointmentSerializer,
    CancelByBusinessSerializer,
    ComplaintCreateSerializer,
    ComplaintSerializer,
    ComplaintStatusSerializer,
    CredentialReviewSerializer,
    CustomerSerializer,
    NurseCredentialAdminSerializer,
    NurseProfileAdminDetailSerializer,
    NurseVerificationSerializer,
    OperationsAppointmentSerializer,
    OperationsNurseSerializer,
    PaymentCreateSerializer,
    PaymentSerializer,
    RefundSerializer,
    ReportsSerializer,
    RescheduleAppointmentSerializer,
)

APPOINTMENT_RELATIONS = ("recipient", "owner", "assigned_nurse", "visit")


def _not_found(detail: str, code: str):
    return BusinessError(detail, code=code, status_code=404)


# --------------------------------------------------------------------------- appointments


class OperationsAppointmentListView(APIView):
    permission_classes = [IsAdmin]
    serializer_class = OperationsAppointmentSerializer

    def get(self, request):
        queryset = Appointment.objects.select_related(*APPOINTMENT_RELATIONS)
        status_filter = request.query_params.get("status")
        if status_filter == "active":
            queryset = queryset.filter(
                status__in=[AppointmentStatus.REQUESTED, AppointmentStatus.CONFIRMED]
            )
        elif status_filter:
            queryset = queryset.filter(status=status_filter)
        date_filter = request.query_params.get("date")
        if date_filter:
            queryset = queryset.filter(scheduled_date=date_filter)
        date_from = request.query_params.get("date_from")
        if date_from:
            queryset = queryset.filter(scheduled_date__gte=date_from)
        date_to = request.query_params.get("date_to")
        if date_to:
            queryset = queryset.filter(scheduled_date__lte=date_to)
        if request.query_params.get("unassigned") == "true":
            queryset = queryset.filter(assigned_nurse__isnull=True)
        nurse_id = request.query_params.get("nurse")
        if nurse_id:
            queryset = queryset.filter(assigned_nurse_id=nurse_id)
        search = request.query_params.get("search", "").strip()
        if search:
            queryset = queryset.filter(
                Q(reference__icontains=search)
                | Q(recipient__full_name__icontains=search)
                | Q(owner__full_name__icontains=search)
                | Q(owner__email__icontains=search)
                | Q(service_name__icontains=search)
            )
        queryset = queryset.order_by("scheduled_date", "time_window")
        return paginate(request, queryset, OperationsAppointmentSerializer)


class AssignAppointmentView(APIView):
    permission_classes = [IsAdmin]
    serializer_class = AssignAppointmentSerializer

    def post(self, request, reference):
        serializer = AssignAppointmentSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        appointment = Appointment.objects.filter(reference=reference).first()
        if appointment is None:
            raise _not_found("Appointment not found.", "appointment_not_found")
        nurse = User.objects.filter(pk=serializer.validated_data["nurse_id"]).first()
        if nurse is None:
            raise _not_found("Nurse not found.", "nurse_not_found")
        appointment = assign_appointment(
            appointment=appointment, nurse=nurse, actor=request.user, request=request
        )
        appointment = Appointment.objects.select_related(*APPOINTMENT_RELATIONS).get(
            pk=appointment.pk
        )
        return Response(
            OperationsAppointmentSerializer(appointment).data, status=status.HTTP_200_OK
        )


class BusinessCancelAppointmentView(APIView):
    permission_classes = [IsAdmin]
    serializer_class = CancelByBusinessSerializer

    def post(self, request, reference):
        serializer = CancelByBusinessSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        appointment = Appointment.objects.filter(reference=reference).first()
        if appointment is None:
            raise _not_found("Appointment not found.", "appointment_not_found")
        appointment = services.business_cancel_appointment(
            appointment=appointment,
            reason=serializer.validated_data["reason"].strip(),
            actor=request.user,
            request=request,
        )
        appointment = Appointment.objects.select_related(*APPOINTMENT_RELATIONS).get(
            pk=appointment.pk
        )
        return Response(OperationsAppointmentSerializer(appointment).data)


class RescheduleAppointmentView(APIView):
    permission_classes = [IsAdmin]
    serializer_class = RescheduleAppointmentSerializer

    def post(self, request, reference):
        serializer = RescheduleAppointmentSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        appointment = Appointment.objects.filter(reference=reference).first()
        if appointment is None:
            raise _not_found("Appointment not found.", "appointment_not_found")
        appointment = services.reschedule_appointment(
            appointment=appointment,
            on_date=serializer.validated_data["scheduled_date"],
            window=serializer.validated_data["time_window"],
            actor=request.user,
            request=request,
        )
        appointment = Appointment.objects.select_related(*APPOINTMENT_RELATIONS).get(
            pk=appointment.pk
        )
        return Response(OperationsAppointmentSerializer(appointment).data)


# --------------------------------------------------------------------------- nurses


class OperationsNurseListView(APIView):
    permission_classes = [IsAdmin]
    serializer_class = OperationsNurseSerializer

    def get(self, request):
        profiles = (
            NurseProfile.objects.select_related("user")
            .prefetch_related("credentials")
            .all()
        )
        search = request.query_params.get("search", "").strip()
        if search:
            profiles = profiles.filter(
                Q(user__full_name__icontains=search)
                | Q(user__email__icontains=search)
                | Q(registration_number__icontains=search)
                | Q(specialities__icontains=search)
            )
        data = OperationsNurseSerializer(profiles, many=True).data
        if request.query_params.get("assignable") == "true":
            data = [item for item in data if item["is_assignable"]]
        if request.query_params.get("pending_verification") == "true":
            data = [item for item in data if not item["verified"]]
        return Response(data)


class NurseDetailView(APIView):
    permission_classes = [IsAdmin]
    serializer_class = NurseProfileAdminDetailSerializer

    def get(self, request, profile_id):
        profile = (
            NurseProfile.objects.select_related("user")
            .prefetch_related("credentials", "availability", "time_off")
            .filter(pk=profile_id)
            .first()
        )
        if profile is None:
            raise _not_found("Nurse profile not found.", "nurse_profile_not_found")
        return Response(NurseProfileAdminDetailSerializer(profile).data)


class NurseVerificationView(APIView):
    permission_classes = [IsAdmin]
    serializer_class = NurseVerificationSerializer

    def _profile(self, profile_id):
        profile = NurseProfile.objects.select_related("user").filter(pk=profile_id).first()
        if profile is None:
            raise _not_found("Nurse profile not found.", "nurse_profile_not_found")
        return profile

    def post(self, request, profile_id):
        serializer = NurseVerificationSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        profile = services.set_nurse_verification(
            profile=self._profile(profile_id),
            verified=True,
            note=serializer.validated_data.get("note", "").strip(),
            actor=request.user,
            request=request,
        )
        return Response(NurseProfileAdminDetailSerializer(profile).data)

    def delete(self, request, profile_id):
        profile = services.set_nurse_verification(
            profile=self._profile(profile_id),
            verified=False,
            note="Verification withdrawn by an administrator.",
            actor=request.user,
            request=request,
        )
        return Response(NurseProfileAdminDetailSerializer(profile).data)


class OperationsDocumentDownloadView(APIView):
    """Administrators read an encrypted credential document through the API, never a path."""

    permission_classes = [IsAdmin]

    @extend_schema(responses={(200, "application/octet-stream"): OpenApiTypes.BINARY})
    def get(self, request, document_id):
        document = (
            NurseDocument.objects.select_related("profile__user")
            .filter(pk=document_id)
            .first()
        )
        if document is None:
            raise _not_found("Document not found.", "document_not_found")
        data = read_document(document)
        audit_record_document(request, document)
        return file_response(document, data)


def audit_record_document(request, document):
    from apps.audit.services import record as audit_record

    audit_record(
        action="document.downloaded",
        request=request,
        target_type="nurse_document",
        target_id=str(document.pk),
        metadata={"by": "administrator"},
    )


class CredentialQueueView(APIView):
    permission_classes = [IsAdmin]
    serializer_class = NurseCredentialAdminSerializer

    def get(self, request):
        queryset = NurseCredential.objects.select_related("profile__user")
        status_filter = request.query_params.get("status", "pending")
        if status_filter != "all":
            queryset = queryset.filter(status=status_filter)
        queryset = queryset.order_by("created_at")
        return paginate(request, queryset, NurseCredentialAdminSerializer)


class CredentialReviewView(APIView):
    permission_classes = [IsAdmin]
    serializer_class = CredentialReviewSerializer

    def post(self, request, credential_id):
        serializer = CredentialReviewSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        credential = (
            NurseCredential.objects.select_related("profile__user")
            .filter(pk=credential_id)
            .first()
        )
        if credential is None:
            raise _not_found("Credential not found.", "credential_not_found")
        decision = request.query_params.get("decision", "")
        if decision not in ("verify", "reject"):
            raise BusinessError(
                "Choose whether to verify or reject this credential.", code="invalid_decision"
            )
        credential = services.review_credential(
            credential=credential,
            approve=decision == "verify",
            note=serializer.validated_data.get("note", "").strip(),
            actor=request.user,
            request=request,
        )
        return Response(NurseCredentialAdminSerializer(credential).data)


class AccountStatusView(APIView):
    permission_classes = [IsAdmin]
    serializer_class = AccountStatusSerializer

    def _user(self, user_id):
        user = User.objects.filter(pk=user_id).first()
        if user is None:
            raise _not_found("Account not found.", "account_not_found")
        return user

    def post(self, request, user_id):
        serializer = AccountStatusSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = services.set_user_active(
            user=self._user(user_id),
            active=False,
            actor=request.user,
            request=request,
            reason=serializer.validated_data.get("reason", "").strip(),
        )
        return Response({"id": str(user.pk), "is_active": user.is_active})

    def delete(self, request, user_id):
        user = services.set_user_active(
            user=self._user(user_id),
            active=True,
            actor=request.user,
            request=request,
            reason="Reinstated by an administrator.",
        )
        return Response({"id": str(user.pk), "is_active": user.is_active})


# --------------------------------------------------------------------------- customers


def _customer_queryset():
    spent = (
        Payment.objects.filter(appointment__owner=OuterRef("pk"))
        .values("appointment__owner")
        .annotate(total=Sum(F("amount_kes") - F("refunded_amount_kes")))
        .values("total")
    )
    return User.objects.filter(role=UserRole.PATIENT).annotate(
        appointment_count=Count("appointments", distinct=True),
        completed_count=Count(
            "appointments",
            filter=Q(appointments__status=AppointmentStatus.COMPLETED),
            distinct=True,
        ),
        recipient_count=Count("care_recipients", distinct=True),
        last_appointment_on=Max("appointments__scheduled_date"),
        total_spent_kes=Coalesce(
            Subquery(spent[:1], output_field=DecimalField(max_digits=12, decimal_places=2)),
            Value(Decimal("0.00")),
        ),
    )


class CustomerListView(APIView):
    permission_classes = [IsAdmin]
    serializer_class = CustomerSerializer

    def get(self, request):
        queryset = _customer_queryset().order_by("-date_joined")
        search = request.query_params.get("search", "").strip()
        if search:
            queryset = queryset.filter(
                Q(full_name__icontains=search)
                | Q(email__icontains=search)
                | Q(phone__icontains=search)
            )
        state = request.query_params.get("state")
        if state == "active":
            queryset = queryset.filter(is_active=True)
        elif state == "suspended":
            queryset = queryset.filter(is_active=False)
        return paginate(request, queryset, CustomerSerializer, default_size=25)


class CustomerDetailView(APIView):
    permission_classes = [IsAdmin]
    serializer_class = CustomerSerializer

    def get(self, request, user_id):
        user = _customer_queryset().filter(pk=user_id).first()
        if user is None:
            raise _not_found("Customer not found.", "customer_not_found")
        appointments = Appointment.objects.filter(owner=user).select_related(
            *APPOINTMENT_RELATIONS
        )[:20]
        payload = CustomerSerializer(user).data
        payload["appointments"] = OperationsAppointmentSerializer(appointments, many=True).data
        payload["payments"] = PaymentSerializer(
            Payment.objects.filter(appointment__owner=user).select_related(
                "appointment", "appointment__recipient", "recorded_by"
            )[:20],
            many=True,
        ).data
        return Response(payload)


# --------------------------------------------------------------------------- catalogue


class ServiceListCreateView(APIView):
    permission_classes = [IsAdmin]
    serializer_class = AdminServiceSerializer

    def get(self, request):
        queryset = Service.objects.annotate(booking_count=Count("appointments"))
        return Response(AdminServiceSerializer(queryset, many=True).data)

    def post(self, request):
        serializer = AdminServiceSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        service = services.save_service(
            service=None, data=serializer.validated_data, actor=request.user, request=request
        )
        return Response(AdminServiceSerializer(service).data, status=status.HTTP_201_CREATED)


class ServiceDetailView(APIView):
    permission_classes = [IsAdmin]
    serializer_class = AdminServiceSerializer

    def _service(self, service_id):
        service = Service.objects.filter(pk=service_id).first()
        if service is None:
            raise _not_found("Service not found.", "service_not_found")
        return service

    def patch(self, request, service_id):
        service = self._service(service_id)
        serializer = AdminServiceSerializer(service, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        service = services.save_service(
            service=service,
            data=serializer.validated_data,
            actor=request.user,
            request=request,
        )
        return Response(AdminServiceSerializer(service).data)


class ServiceAreaListCreateView(APIView):
    permission_classes = [IsAdmin]
    serializer_class = AdminServiceAreaSerializer

    def get(self, request):
        queryset = ServiceArea.objects.annotate(booking_count=Count("appointments"))
        return Response(AdminServiceAreaSerializer(queryset, many=True).data)

    def post(self, request):
        serializer = AdminServiceAreaSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        area = services.save_service_area(
            area=None, data=serializer.validated_data, actor=request.user, request=request
        )
        return Response(
            AdminServiceAreaSerializer(area).data, status=status.HTTP_201_CREATED
        )


class ServiceAreaDetailView(APIView):
    permission_classes = [IsAdmin]
    serializer_class = AdminServiceAreaSerializer

    def _area(self, area_id):
        area = ServiceArea.objects.filter(pk=area_id).first()
        if area is None:
            raise _not_found("Service area not found.", "service_area_not_found")
        return area

    def patch(self, request, area_id):
        area = self._area(area_id)
        serializer = AdminServiceAreaSerializer(area, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        area = services.save_service_area(
            area=area,
            data=serializer.validated_data,
            actor=request.user,
            request=request,
        )
        return Response(AdminServiceAreaSerializer(area).data)


# --------------------------------------------------------------------------- complaints


class ComplaintListCreateView(APIView):
    permission_classes = [IsAdmin]
    serializer_class = ComplaintSerializer

    def get(self, request):
        queryset = Complaint.objects.select_related("appointment")
        state = request.query_params.get("status")
        if state == "open":
            queryset = queryset.filter(
                status__in=[ComplaintStatus.NEW, ComplaintStatus.IN_REVIEW]
            )
        elif state:
            queryset = queryset.filter(status=state)
        return paginate(request, queryset, ComplaintSerializer, default_size=25)

    def post(self, request):
        serializer = ComplaintCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        raise_by = serializer.validated_data.get("raised_by_email", "").strip()
        data = dict(serializer.validated_data)
        data["raised_by"] = (
            User.objects.filter(email__iexact=raise_by).first() if raise_by else None
        )
        complaint = services.create_complaint(
            data=data, actor=request.user, request=request
        )
        return Response(
            ComplaintSerializer(complaint).data, status=status.HTTP_201_CREATED
        )


class ComplaintStatusView(APIView):
    permission_classes = [IsAdmin]
    serializer_class = ComplaintStatusSerializer

    def post(self, request, complaint_id):
        serializer = ComplaintStatusSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        complaint = Complaint.objects.filter(pk=complaint_id).first()
        if complaint is None:
            raise _not_found("Complaint not found.", "complaint_not_found")
        complaint = services.update_complaint(
            complaint=complaint,
            status=serializer.validated_data["status"],
            note=serializer.validated_data.get("note", "").strip(),
            actor=request.user,
            request=request,
        )
        return Response(ComplaintSerializer(complaint).data)


# --------------------------------------------------------------------------- payments


class PaymentListCreateView(APIView):
    permission_classes = [IsAdmin]
    serializer_class = PaymentSerializer

    def get(self, request):
        queryset = Payment.objects.select_related(
            "appointment", "appointment__recipient", "recorded_by"
        )
        status_filter = request.query_params.get("status")
        if status_filter:
            queryset = queryset.filter(status=status_filter)
        method_filter = request.query_params.get("method")
        if method_filter:
            queryset = queryset.filter(method=method_filter)
        return paginate(request, queryset, PaymentSerializer, default_size=25)

    def post(self, request):
        serializer = PaymentCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        payment = services.record_payment(
            data=serializer.validated_data, actor=request.user, request=request
        )
        return Response(
            PaymentSerializer(payment).data, status=status.HTTP_201_CREATED
        )


class PaymentRefundView(APIView):
    permission_classes = [IsAdmin]
    serializer_class = RefundSerializer

    def post(self, request, payment_id):
        serializer = RefundSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        payment = Payment.objects.filter(pk=payment_id).first()
        if payment is None:
            raise _not_found("Payment not found.", "payment_not_found")
        payment = services.refund_payment(
            payment=payment,
            amount=serializer.validated_data["amount_kes"],
            reason=serializer.validated_data["reason"].strip(),
            actor=request.user,
            request=request,
        )
        return Response(PaymentSerializer(payment).data)


# --------------------------------------------------------------------------- gateway payments


class GatewayTransactionListView(APIView):
    permission_classes = [IsAdmin]
    serializer_class = GatewayTransactionSerializer

    def get(self, request):
        queryset = GatewayTransaction.objects.select_related(
            "appointment", "appointment__recipient", "appointment__owner"
        ).prefetch_related("refunds")
        status_filter = request.query_params.get("status")
        if status_filter:
            queryset = queryset.filter(status=status_filter)
        search = request.query_params.get("search", "").strip()
        if search:
            queryset = queryset.filter(
                Q(reference__icontains=search)
                | Q(appointment__reference__icontains=search)
                | Q(email__icontains=search)
            )
        return paginate(request, queryset, GatewayTransactionSerializer, default_size=25)


def _gateway_transaction(transaction_id):
    gateway = (
        GatewayTransaction.objects.select_related(
            "appointment", "appointment__recipient", "appointment__owner"
        )
        .prefetch_related("refunds")
        .filter(pk=transaction_id)
        .first()
    )
    if gateway is None:
        raise _not_found("Payment transaction not found.", "gateway_transaction_not_found")
    return gateway


class GatewayTransactionReconcileView(APIView):
    permission_classes = [IsAdmin]
    serializer_class = GatewayTransactionSerializer

    def post(self, request, transaction_id):
        gateway = _gateway_transaction(transaction_id)
        reconcile_transaction(transaction=gateway, actor=request.user, request=request)
        return Response(GatewayTransactionSerializer(_gateway_transaction(transaction_id)).data)


class GatewayTransactionRefundView(APIView):
    permission_classes = [IsAdmin]
    serializer_class = RefundTransactionSerializer

    def post(self, request, transaction_id):
        serializer = RefundTransactionSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        gateway = _gateway_transaction(transaction_id)
        refund = refund_transaction(
            transaction=gateway,
            amount=serializer.validated_data["amount_kes"],
            reason=serializer.validated_data["reason"].strip(),
            actor=request.user,
            request=request,
        )
        return Response(
            {
                "transaction": GatewayTransactionSerializer(
                    _gateway_transaction(transaction_id)
                ).data,
                "refund": RefundRequestSerializer(refund).data,
            }
        )


class GatewayReconcileAllView(APIView):
    """Re-check recent unfinished checkouts against PesaCore."""

    permission_classes = [IsAdmin]
    serializer_class = GatewayTransactionSerializer

    def post(self, request):
        horizon = timezone.now() - datetime.timedelta(days=7)
        pending = GatewayTransaction.objects.filter(
            status__in=["initialized", "pending"], initiated_at__gte=horizon
        ).order_by("initiated_at")[:25]
        checked = 0
        changed = 0
        errors = 0
        for gateway in pending:
            before = gateway.status
            try:
                reconcile_transaction(transaction=gateway, actor=request.user, request=request)
            except BusinessError:
                errors += 1
                continue
            checked += 1
            gateway.refresh_from_db(fields=["status"])
            if gateway.status != before:
                changed += 1
        return Response({"checked": checked, "changed": changed, "errors": errors})


# --------------------------------------------------------------------------- reports


class ReportsSummaryView(APIView):
    permission_classes = [IsAdmin]
    serializer_class = ReportsSerializer

    def get(self, request):
        today = timezone.localdate()
        horizon = today + datetime.timedelta(days=7)
        status_counts = {
            row["status"]: row["count"]
            for row in Appointment.objects.values("status").annotate(count=Count("id"))
        }
        upcoming = Visit.objects.filter(
            status__in=[VisitStatus.SCHEDULED, VisitStatus.EN_ROUTE, VisitStatus.IN_PROGRESS],
            appointment__scheduled_date__gte=today,
            appointment__scheduled_date__lte=horizon,
        ).count()
        money = Payment.objects.aggregate(
            recorded=Coalesce(Sum("amount_kes"), Value(Decimal("0.00"))),
            refunded=Coalesce(Sum("refunded_amount_kes"), Value(Decimal("0.00"))),
        )
        nurse_total = NurseProfile.objects.count()
        nurse_verified = NurseProfile.objects.filter(verified_at__isnull=False).count()
        nurse_load = (
            Visit.objects.filter(
                status=VisitStatus.COMPLETED,
                completed_at__gte=timezone.now() - datetime.timedelta(days=30),
            )
            .values("nurse__full_name")
            .annotate(completed=Count("id"))
            .order_by("-completed")[:8]
        )
        areas = (
            ServiceArea.objects.annotate(
                booking_count=Count("appointments"),
                active_count=Count(
                    "appointments",
                    filter=Q(
                        appointments__status__in=[
                            AppointmentStatus.REQUESTED,
                            AppointmentStatus.CONFIRMED,
                        ]
                    ),
                ),
            )
            .order_by("-booking_count", "name")
            .values("name", "sub_county", "is_active", "booking_count", "active_count")[:20]
        )
        return Response(
            {
                "generated_at": timezone.now(),
                "appointments": {
                    "by_status": status_counts,
                    "requested": status_counts.get(AppointmentStatus.REQUESTED, 0),
                    "confirmed": status_counts.get(AppointmentStatus.CONFIRMED, 0),
                    "completed": status_counts.get(AppointmentStatus.COMPLETED, 0),
                    "cancelled": status_counts.get(AppointmentStatus.CANCELLED_BY_PATIENT, 0)
                    + status_counts.get(AppointmentStatus.CANCELLED_BY_BUSINESS, 0),
                    "missed": status_counts.get(AppointmentStatus.MISSED, 0),
                    "unassigned": Appointment.objects.filter(
                        status__in=[
                            AppointmentStatus.REQUESTED,
                            AppointmentStatus.CONFIRMED,
                        ],
                        assigned_nurse__isnull=True,
                    ).count(),
                    "today": Appointment.objects.filter(scheduled_date=today).count(),
                    "upcoming_visits": upcoming,
                },
                "nurses": {
                    "total": nurse_total,
                    "verified": nurse_verified,
                    "pending_verification": nurse_total - nurse_verified,
                    "pending_credentials": NurseCredential.objects.filter(
                        status=CredentialStatus.PENDING
                    ).count(),
                },
                "complaints": {
                    "open": Complaint.objects.filter(
                        status__in=[ComplaintStatus.NEW, ComplaintStatus.IN_REVIEW]
                    ).count(),
                    "resolved": Complaint.objects.filter(
                        status=ComplaintStatus.RESOLVED
                    ).count(),
                },
                "money": {
                    "recorded_kes": str(money["recorded"]),
                    "refunded_kes": str(money["refunded"]),
                    "net_kes": str(money["recorded"] - money["refunded"]),
                },
                "areas": list(areas),
                "nurse_load": list(nurse_load),
            }
        )
