from datetime import timedelta
from decimal import Decimal

import pytest
from django.utils import timezone
from rest_framework.test import APIClient

from apps.accounts.models import UserRole, UserSession
from apps.accounts.tokens import issue_tokens
from apps.audit.models import AuditEvent
from apps.bookings.models import Appointment, AppointmentStatus
from apps.catalogue.models import Service, ServiceArea, ServiceCategory
from apps.nurses.models import (
    CredentialKind,
    CredentialStatus,
    NurseAvailability,
    NurseCredential,
)
from apps.operations.models import Complaint, ComplaintStatus, Payment
from apps.patients.models import CareRecipient, ensure_patient_profile
from apps.visits.models import Visit, VisitStatus
from conftest import make_user

pytestmark = pytest.mark.django_db

BASE = "/api/v1/operations"


def client_for(user):
    access, _refresh, _session = issue_tokens(user, None, amr=("pwd", "totp"))
    client = APIClient()
    client.credentials(HTTP_AUTHORIZATION=f"Bearer {access}")
    return client


def future_date(days=3, weekday=0):
    value = timezone.localdate() + timedelta(days=days)
    while value.weekday() != weekday:
        value += timedelta(days=1)
    return value


@pytest.fixture
def area(db):
    return ServiceArea.objects.create(name="Westlands", delivery_fee_kes=Decimal("200"))


@pytest.fixture
def service(db):
    return Service.objects.create(
        name="Home nursing visit",
        slug="home-nursing-visit",
        category=ServiceCategory.NURSING,
        summary="Nursing care at home.",
        description="A registered nurse visits.",
        duration_minutes=90,
        price_kes=Decimal("4500"),
    )


@pytest.fixture
def appointment(patient, service, area):
    ensure_patient_profile(patient)
    recipient = CareRecipient.objects.get(owner=patient, is_self=True)
    return Appointment.objects.create(
        reference="NHC-261212-ADMIN1",
        owner=patient,
        recipient=recipient,
        service=service,
        service_name=service.name,
        service_slug=service.slug,
        duration_minutes=service.duration_minutes,
        area=area,
        area_name=area.name,
        address_line1="12 Riverside Drive",
        contact_phone="+254722000111",
        scheduled_date=future_date(),
        time_window="morning",
        price_kes=service.price_kes,
        delivery_fee_kes=area.delivery_fee_kes,
        total_kes=service.price_kes + area.delivery_fee_kes,
        consent_confirmed_at=timezone.now(),
        consent_version="2026-12",
    )


@pytest.fixture
def nurse_user(db):
    nurse = make_user("nurse.admin@example.com", role=UserRole.NURSE, full_name="Nurse Amani")
    nurse.mfa_enabled = True
    nurse.save(update_fields=["mfa_enabled"])
    profile = nurse.nurse_profile
    profile.registration_number = "NCK-9001"
    profile.is_accepting_visits = True
    profile.save()
    NurseAvailability.objects.create(
        profile=profile, weekday=0, start_time="08:00", end_time="18:00"
    )
    return nurse


@pytest.fixture
def licence(nurse_user):
    return NurseCredential.objects.create(
        profile=nurse_user.nurse_profile,
        kind=CredentialKind.NURSING_LICENSE,
        title="Nursing council licence",
        reference_number="NCK-9001",
        expires_on=timezone.localdate() + timedelta(days=365),
    )


@pytest.fixture
def admin_client(admin_user):
    return client_for(admin_user)


@pytest.fixture
def patient_client(patient):
    return client_for(patient)


class TestAccess:
    @pytest.mark.parametrize(
        "path",
        [
            f"{BASE}/customers",
            f"{BASE}/nurses",
            f"{BASE}/services",
            f"{BASE}/areas",
            f"{BASE}/complaints",
            f"{BASE}/payments",
            f"{BASE}/reports/summary",
            f"{BASE}/credentials",
            f"{BASE}/appointments",
        ],
    )
    def test_patient_cannot_use_admin_dashboard(self, patient_client, path):
        assert patient_client.get(path).status_code == 403

    def test_nurse_cannot_suspend_an_account(self, nurse_user, patient):
        client = client_for(nurse_user)
        response = client.post(f"{BASE}/customers/{patient.pk}/suspend", {}, format="json")
        assert response.status_code == 403


class TestCustomers:
    def test_admin_lists_customers_with_counts(self, admin_client, patient, appointment):
        response = admin_client.get(f"{BASE}/customers")
        assert response.status_code == 200
        row = next(item for item in response.data["results"] if item["email"] == patient.email)
        assert row["appointment_count"] == 1
        assert row["recipient_count"] == 1
        assert row["last_appointment_on"] == appointment.scheduled_date.isoformat()

    def test_search_filters_customers(self, admin_client, patient):
        response = admin_client.get(f"{BASE}/customers?search=nobody-here")
        assert response.data["results"] == []

    def test_detail_includes_appointments_and_payments(
        self, admin_client, patient, appointment
    ):
        Payment.objects.create(
            reference="PAY-1",
            appointment=appointment,
            amount_kes=Decimal("4700"),
            method="cash",
            received_on=timezone.localdate(),
        )
        response = admin_client.get(f"{BASE}/customers/{patient.pk}")
        assert response.status_code == 200
        assert response.data["appointments"][0]["reference"] == appointment.reference
        assert response.data["payments"][0]["amount_kes"] == "4700.00"

    def test_suspend_revokes_sessions_and_audits(self, admin_client, patient):
        UserSession.objects.create(
            user=patient,
            jti="jti-1",
            expires_at=timezone.now() + timedelta(days=1),
        )
        response = admin_client.post(
            f"{BASE}/customers/{patient.pk}/suspend",
            {"reason": "Repeated misuse of the booking form."},
            format="json",
        )
        assert response.status_code == 200, response.data
        patient.refresh_from_db()
        assert patient.is_active is False
        assert patient.auth_version == 1
        assert UserSession.objects.get(user=patient).revoked_at is not None
        assert AuditEvent.objects.filter(action="account.suspended", target_id=str(patient.pk)).exists()

    def test_admin_cannot_suspend_themselves(self, admin_client, admin_user):
        response = admin_client.post(f"{BASE}/customers/{admin_user.pk}/suspend", {}, format="json")
        assert response.status_code == 400
        assert response.data["error"]["code"] == "cannot_change_self"

    def test_restore_reactivates_account(self, admin_client, patient):
        patient.is_active = False
        patient.save(update_fields=["is_active"])
        response = admin_client.delete(f"{BASE}/customers/{patient.pk}/restore")
        assert response.status_code == 200
        patient.refresh_from_db()
        assert patient.is_active is True
        assert AuditEvent.objects.filter(action="account.reactivated").exists()

    def test_suspend_unknown_account_returns_404(self, admin_client):
        response = admin_client.post(
            f"{BASE}/customers/00000000-0000-0000-0000-000000000000/suspend",
            {},
            format="json",
        )
        assert response.status_code == 404


class TestBookingOversight:
    def test_cancel_by_business_closes_visit(self, admin_client, appointment, nurse_user):
        Visit.objects.create(appointment=appointment, nurse=nurse_user)
        appointment.assigned_nurse = nurse_user
        appointment.status = AppointmentStatus.CONFIRMED
        appointment.save()
        response = admin_client.post(
            f"{BASE}/appointments/{appointment.reference}/cancel",
            {"reason": "Nurse unavailable after a road closure."},
            format="json",
        )
        assert response.status_code == 200, response.data
        appointment.refresh_from_db()
        assert appointment.status == AppointmentStatus.CANCELLED_BY_BUSINESS
        assert appointment.cancelled_at is not None
        assert Visit.objects.get(appointment=appointment).status == VisitStatus.MISSED
        assert AuditEvent.objects.filter(action="appointment.cancelled_by_business").exists()

    def test_cancel_refuses_started_visit(self, admin_client, appointment, nurse_user):
        Visit.objects.create(appointment=appointment, nurse=nurse_user, status=VisitStatus.IN_PROGRESS)
        response = admin_client.post(
            f"{BASE}/appointments/{appointment.reference}/cancel",
            {"reason": "Requested by the family."},
            format="json",
        )
        assert response.status_code == 409
        assert response.data["error"]["code"] == "visit_already_started"

    def test_cancel_requires_a_reason(self, admin_client, appointment):
        response = admin_client.post(
            f"{BASE}/appointments/{appointment.reference}/cancel", {"reason": ""}, format="json"
        )
        assert response.status_code == 400

    def test_reschedule_moves_unassigned_appointment(self, admin_client, appointment):
        new_date = future_date(days=1, weekday=3)
        if new_date == appointment.scheduled_date:
            new_date += timedelta(days=7)
        response = admin_client.post(
            f"{BASE}/appointments/{appointment.reference}/reschedule",
            {"scheduled_date": new_date.isoformat(), "time_window": "afternoon"},
            format="json",
        )
        assert response.status_code == 200, response.data
        appointment.refresh_from_db()
        assert appointment.scheduled_date == new_date
        assert appointment.time_window == "afternoon"
        assert AuditEvent.objects.filter(action="appointment.rescheduled").exists()

    def test_reschedule_rejects_sunday(self, admin_client, appointment):
        sunday = future_date(days=4, weekday=6)
        response = admin_client.post(
            f"{BASE}/appointments/{appointment.reference}/reschedule",
            {"scheduled_date": sunday.isoformat(), "time_window": "morning"},
            format="json",
        )
        assert response.status_code == 400

    def test_reschedule_checks_assigned_nurse_availability(
        self, admin_client, appointment, nurse_user
    ):
        Visit.objects.create(appointment=appointment, nurse=nurse_user)
        appointment.assigned_nurse = nurse_user
        appointment.status = AppointmentStatus.CONFIRMED
        appointment.save()
        thursday = future_date(days=4, weekday=3)
        response = admin_client.post(
            f"{BASE}/appointments/{appointment.reference}/reschedule",
            {"scheduled_date": thursday.isoformat(), "time_window": "morning"},
            format="json",
        )
        assert response.status_code == 409
        assert response.data["error"]["code"] == "nurse_not_available"

    def test_oversight_search_and_filters(self, admin_client, appointment):
        assert admin_client.get(f"{BASE}/appointments?search=ADMIN1").data["results"]
        assert admin_client.get(f"{BASE}/appointments?search=nobody").data["results"] == []
        assert admin_client.get(f"{BASE}/appointments?unassigned=true").data["results"]
        active = admin_client.get(f"{BASE}/appointments?status=active").data
        assert active["count"] == 1
        assert active["results"][0]["status"] == "requested"


class TestCredentialReview:
    def test_pending_queue_lists_submission(self, admin_client, licence):
        response = admin_client.get(f"{BASE}/credentials")
        assert response.status_code == 200
        assert response.data["results"][0]["reference_number"] == "NCK-9001"
        assert response.data["results"][0]["nurse_email"] == "nurse.admin@example.com"

    def test_admin_verifies_credential(self, admin_client, licence, admin_user):
        response = admin_client.post(
            f"{BASE}/credentials/{licence.pk}/review?decision=verify",
            {"note": "Checked against the council register."},
            format="json",
        )
        assert response.status_code == 200, response.data
        licence.refresh_from_db()
        assert licence.status == CredentialStatus.VERIFIED
        assert licence.verified_by == admin_user
        assert AuditEvent.objects.filter(action="credential.verified").exists()

    def test_admin_rejects_credential(self, admin_client, licence):
        response = admin_client.post(
            f"{BASE}/credentials/{licence.pk}/review?decision=reject",
            {"note": "Reference number does not match."},
            format="json",
        )
        assert response.status_code == 200
        licence.refresh_from_db()
        assert licence.status == CredentialStatus.REJECTED
        assert licence.review_note.startswith("Reference number")

    def test_credential_cannot_be_reviewed_twice(self, admin_client, licence):
        licence.status = CredentialStatus.VERIFIED
        licence.save()
        response = admin_client.post(
            f"{BASE}/credentials/{licence.pk}/review?decision=reject", {}, format="json"
        )
        assert response.status_code == 409

    def test_review_requires_a_decision(self, admin_client, licence):
        response = admin_client.post(
            f"{BASE}/credentials/{licence.pk}/review", {}, format="json"
        )
        assert response.status_code == 400


class TestNurseVerification:
    def test_profile_needs_current_licence(self, admin_client, nurse_user):
        response = admin_client.post(
            f"{BASE}/nurses/{nurse_user.nurse_profile.pk}/verification", {}, format="json"
        )
        assert response.status_code == 409
        assert response.data["error"]["code"] == "licence_required"

    def test_verify_and_revoke_profile(self, admin_client, nurse_user, licence):
        licence.status = CredentialStatus.VERIFIED
        licence.save()
        profile_id = nurse_user.nurse_profile.pk
        response = admin_client.post(
            f"{BASE}/nurses/{profile_id}/verification",
            {"note": "Licence checked."},
            format="json",
        )
        assert response.status_code == 200, response.data
        assert response.data["verified"] is True
        revoke = admin_client.delete(f"{BASE}/nurses/{profile_id}/verification")
        assert revoke.status_code == 200
        assert revoke.data["verified"] is False
        assert AuditEvent.objects.filter(action="nurse.verification_revoked").exists()

    def test_nurse_detail_shows_credentials_and_availability(self, admin_client, nurse_user, licence):
        response = admin_client.get(f"{BASE}/nurses/{nurse_user.nurse_profile.pk}")
        assert response.status_code == 200
        assert response.data["credentials"][0]["id"] == str(licence.pk)
        assert response.data["availability"][0]["weekday"] == 0
        assert response.data["pending_credentials"] == 1

    def test_suspend_nurse_blocks_assignability(self, admin_client, nurse_user, licence):
        licence.status = CredentialStatus.VERIFIED
        licence.save()
        nurse_user.nurse_profile.verified_at = timezone.now()
        nurse_user.nurse_profile.save()
        response = admin_client.post(
            f"{BASE}/nurses/{nurse_user.pk}/suspend", {"reason": "Investigation open."}, format="json"
        )
        assert response.status_code == 200
        nurse_user.refresh_from_db()
        assert nurse_user.is_active is False
        nurses = admin_client.get(f"{BASE}/nurses").data
        row = next(item for item in nurses if item["user_id"] == str(nurse_user.pk))
        assert row["is_assignable"] is False


class TestServicesAndAreas:
    def test_admin_creates_service_with_generated_slug(self, admin_client):
        response = admin_client.post(
            f"{BASE}/services",
            {
                "name": "Postnatal check",
                "category": "maternal",
                "summary": "A check for mother and baby.",
                "description": "Includes blood pressure and newborn review.",
                "duration_minutes": 90,
                "price_kes": "5200.00",
            },
            format="json",
        )
        assert response.status_code == 201, response.data
        assert response.data["slug"] == "postnatal-check"
        assert AuditEvent.objects.filter(action="service.created").exists()

    def test_price_must_be_positive(self, admin_client, service):
        response = admin_client.patch(
            f"{BASE}/services/{service.pk}", {"price_kes": "0"}, format="json"
        )
        assert response.status_code == 400

    def test_price_change_is_audited(self, admin_client, service):
        response = admin_client.patch(
            f"{BASE}/services/{service.pk}", {"price_kes": "4800.00"}, format="json"
        )
        assert response.status_code == 200, response.data
        service.refresh_from_db()
        assert service.price_kes == Decimal("4800.00")
        event = AuditEvent.objects.filter(action="service.updated").first()
        assert event.metadata["price_kes"] == "4800.00"

    def test_duration_is_bounded(self, admin_client, service):
        response = admin_client.patch(
            f"{BASE}/services/{service.pk}", {"duration_minutes": 5}, format="json"
        )
        assert response.status_code == 400

    def test_admin_creates_area_and_rejects_negative_fee(self, admin_client):
        response = admin_client.post(
            f"{BASE}/areas",
            {"name": "Karen", "sub_county": "Langata", "delivery_fee_kes": "300.00"},
            format="json",
        )
        assert response.status_code == 201, response.data
        assert admin_client.post(
            f"{BASE}/areas",
            {"name": "Kilimani", "delivery_fee_kes": "-1"},
            format="json",
        ).status_code == 400

    def test_inactive_service_hides_from_public_catalogue(self, admin_client, service):
        admin_client.patch(f"{BASE}/services/{service.pk}", {"is_active": False}, format="json")
        public = APIClient().get("/api/v1/catalogue/services")
        assert all(item["slug"] != service.slug for item in public.data)


class TestPagination:
    def test_appointments_page_has_envelope(self, admin_client, appointment):
        response = admin_client.get(f"{BASE}/appointments?page_size=1")
        assert response.status_code == 200
        assert response.data["count"] == 1
        assert response.data["page"] == 1
        assert response.data["pages"] == 1
        assert response.data["next"] is None
        assert len(response.data["results"]) == 1

    def test_page_beyond_the_end_is_empty_but_has_count(self, admin_client, appointment):
        response = admin_client.get(f"{BASE}/appointments?page=3&page_size=1")
        assert response.data["count"] == 1
        assert response.data["results"] == []

    def test_page_size_is_capped(self, admin_client, appointment):
        response = admin_client.get(f"{BASE}/customers?page_size=9999")
        assert response.data["page_size"] == 100

    def test_reschedule_notifies_the_family(
        self, admin_client, appointment, patient
    ):
        from apps.notifications.models import Notification

        new_date = future_date(days=1, weekday=3)
        if new_date == appointment.scheduled_date:
            new_date += timedelta(days=7)
        response = admin_client.post(
            f"{BASE}/appointments/{appointment.reference}/reschedule",
            {"scheduled_date": new_date.isoformat(), "time_window": "afternoon"},
            format="json",
        )
        assert response.status_code == 200, response.data
        assert Notification.objects.filter(
            user=patient, kind="appointment_rescheduled"
        ).exists()


class TestComplaints:
    payload = {
        "raised_by_name": "Mary Wambui",
        "raised_by_phone": "+254711000222",
        "category": "scheduling",
        "subject": "Nurse arrived late",
        "details": "The visit started two hours after the agreed window.",
    }

    def test_admin_logs_complaint(self, admin_client, patient):
        payload = {**self.payload, "raised_by_email": patient.email}
        response = admin_client.post(f"{BASE}/complaints", payload, format="json")
        assert response.status_code == 201, response.data
        complaint = Complaint.objects.get()
        assert complaint.reference.startswith("CMP-")
        assert complaint.raised_by == patient
        assert complaint.status == ComplaintStatus.NEW
        assert AuditEvent.objects.filter(action="complaint.logged").exists()

    def test_unknown_appointment_reference_is_rejected(self, admin_client):
        response = admin_client.post(
            f"{BASE}/complaints",
            {**self.payload, "appointment_reference": "NHC-NOPE"},
            format="json",
        )
        assert response.status_code == 400

    def test_closing_requires_a_note(self, admin_client, patient):
        complaint = Complaint.objects.create(
            reference="CMP-1",
            raised_by_name="Mary Wambui",
            category="scheduling",
            subject="Late arrival",
            details="Two hours late.",
        )
        response = admin_client.post(
            f"{BASE}/complaints/{complaint.pk}/status",
            {"status": "resolved", "note": ""},
            format="json",
        )
        assert response.status_code == 400

    def test_resolve_records_note_and_time(self, admin_client, patient):
        complaint = Complaint.objects.create(
            reference="CMP-2",
            raised_by_name="Mary Wambui",
            category="scheduling",
            subject="Late arrival",
            details="Two hours late.",
        )
        response = admin_client.post(
            f"{BASE}/complaints/{complaint.pk}/status",
            {"status": "resolved", "note": "Called the family and waived the fee."},
            format="json",
        )
        assert response.status_code == 200, response.data
        complaint.refresh_from_db()
        assert complaint.resolved_at is not None
        assert "waived the fee" in complaint.resolution_note
        assert AuditEvent.objects.filter(action="complaint.status_updated").exists()


class TestPayments:
    def test_admin_records_payment(self, admin_client, appointment):
        response = admin_client.post(
            f"{BASE}/payments",
            {
                "appointment_reference": appointment.reference,
                "amount_kes": "4700.00",
                "method": "bank_transfer",
                "receipt_number": "TRX-88",
            },
            format="json",
        )
        assert response.status_code == 201, response.data
        payment = Payment.objects.get()
        assert payment.reference.startswith("PAY-")
        assert response.data["appointment_reference"] == appointment.reference
        assert AuditEvent.objects.filter(action="payment.recorded").exists()

    def test_cancelled_appointment_takes_no_payment(self, admin_client, appointment):
        appointment.status = AppointmentStatus.CANCELLED_BY_BUSINESS
        appointment.save()
        response = admin_client.post(
            f"{BASE}/payments",
            {
                "appointment_reference": appointment.reference,
                "amount_kes": "100",
                "method": "cash",
            },
            format="json",
        )
        assert response.status_code == 409

    def test_future_received_date_is_rejected(self, admin_client, appointment):
        response = admin_client.post(
            f"{BASE}/payments",
            {
                "appointment_reference": appointment.reference,
                "amount_kes": "100",
                "method": "cash",
                "received_on": (timezone.localdate() + timedelta(days=1)).isoformat(),
            },
            format="json",
        )
        assert response.status_code == 400

    def test_partial_then_full_refund(self, admin_client, appointment):
        payment = Payment.objects.create(
            reference="PAY-2",
            appointment=appointment,
            amount_kes=Decimal("4700"),
            method="cash",
            received_on=timezone.localdate(),
        )
        partial = admin_client.post(
            f"{BASE}/payments/{payment.pk}/refund",
            {"amount_kes": "700.00", "reason": "Shortened visit."},
            format="json",
        )
        assert partial.status_code == 200, partial.data
        assert partial.data["status"] == "partially_refunded"
        full = admin_client.post(
            f"{BASE}/payments/{payment.pk}/refund",
            {"amount_kes": "4000.00", "reason": "Care did not proceed."},
            format="json",
        )
        assert full.status_code == 200
        assert full.data["status"] == "refunded"
        assert AuditEvent.objects.filter(action="payment.refunded").exists()

    def test_cannot_refund_more_than_received(self, admin_client, appointment):
        payment = Payment.objects.create(
            reference="PAY-3",
            appointment=appointment,
            amount_kes=Decimal("1000"),
            method="cash",
            received_on=timezone.localdate(),
        )
        response = admin_client.post(
            f"{BASE}/payments/{payment.pk}/refund",
            {"amount_kes": "1200.00", "reason": "Duplicate charge."},
            format="json",
        )
        assert response.status_code == 400


class TestReports:
    def test_summary_counts_operations(self, admin_client, appointment, licence, patient):
        Complaint.objects.create(
            reference="CMP-3",
            raised_by_name="Mary Wambui",
            category="billing",
            subject="Invoice query",
            details="Asked for an itemised invoice.",
        )
        Payment.objects.create(
            reference="PAY-4",
            appointment=appointment,
            amount_kes=Decimal("4700"),
            method="cash",
            received_on=timezone.localdate(),
        )
        response = admin_client.get(f"{BASE}/reports/summary")
        assert response.status_code == 200, response.data
        assert response.data["appointments"]["requested"] == 1
        assert response.data["nurses"]["pending_credentials"] == 1
        assert response.data["complaints"]["open"] == 1
        assert response.data["money"]["net_kes"] == "4700.00"
        assert response.data["areas"][0]["booking_count"] == 1
