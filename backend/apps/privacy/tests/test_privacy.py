import json
from datetime import timedelta
from decimal import Decimal

import pytest
from django.utils import timezone
from rest_framework.test import APIClient

from apps.accounts.tokens import issue_tokens
from apps.audit.models import AuditEvent
from apps.bookings.models import Appointment
from apps.catalogue.models import Service, ServiceArea, ServiceCategory
from apps.operations.models import Payment, PaymentMethod
from apps.patients.models import CareRecipient, ensure_patient_profile
from apps.privacy.models import DataSubjectRequest
from conftest import make_user

pytestmark = pytest.mark.django_db

BASE = "/api/v1/privacy"


def client_for(user):
    access, _refresh, _session = issue_tokens(user, None, amr=("pwd", "totp"))
    client = APIClient()
    client.credentials(HTTP_AUTHORIZATION=f"Bearer {access}")
    return client


def future_date(days=3):
    value = timezone.localdate() + timedelta(days=days)
    while value.weekday() == 6:
        value += timedelta(days=1)
    return value


@pytest.fixture
def appointment(patient):
    ensure_patient_profile(patient)
    area = ServiceArea.objects.create(name="Westlands", delivery_fee_kes=Decimal("200"))
    service = Service.objects.create(
        name="Home nursing visit",
        slug="home-nursing-visit",
        category=ServiceCategory.NURSING,
        summary="Nursing care at home.",
        description="A registered nurse visits.",
        duration_minutes=90,
        price_kes=Decimal("4500"),
    )
    return Appointment.objects.create(
        reference="NHC-261214-DSR001",
        owner=patient,
        recipient=CareRecipient.objects.get(owner=patient, is_self=True),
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


class TestRequests:
    def test_patient_creates_one_request_with_a_due_date(self, patient):
        client = client_for(patient)
        response = client.post(
            f"{BASE}/requests",
            {"request_type": "export", "details": "Please send a copy by email."},
            format="json",
        )
        assert response.status_code == 201, response.data
        assert response.data["status"] == "received"
        row = DataSubjectRequest.objects.get()
        assert row.user == patient
        assert row.reference.startswith("DSR-")
        assert row.due_at > timezone.now() + timedelta(days=29)
        assert AuditEvent.objects.filter(action="privacy.request_created").exists()

    def test_second_open_request_is_refused(self, patient):
        client = client_for(patient)
        first = client.post(f"{BASE}/requests", {"request_type": "export"}, format="json")
        assert first.status_code == 201
        second = client.post(f"{BASE}/requests", {"request_type": "erasure"}, format="json")
        assert second.status_code == 409
        assert second.data["error"]["code"] == "request_already_open"

    def test_list_shows_only_own_requests(self, patient):
        other = make_user("other@example.com")
        DataSubjectRequest.objects.create(
            reference="DSR-261214-AAAA",
            user=other,
            request_type="export",
            details="",
            due_at=timezone.now() + timedelta(days=30),
        )
        client = client_for(patient)
        client.post(f"{BASE}/requests", {"request_type": "correction"}, format="json")
        response = client.get(f"{BASE}/requests")
        assert response.status_code == 200
        assert len(response.data) == 1
        assert response.data[0]["request_type"] == "correction"

    def test_invalid_type_is_refused(self, patient):
        client = client_for(patient)
        response = client.post(f"{BASE}/requests", {"request_type": "delete_all"}, format="json")
        assert response.status_code == 400


class TestExport:
    def test_export_contains_own_records_only(self, patient, appointment):
        other = make_user("other@example.com")
        ensure_patient_profile(other)
        Payment.objects.create(
            reference="PAY-261214-AAAA",
            appointment=appointment,
            amount_kes=Decimal("4700"),
            method=PaymentMethod.CASH,
            received_on=timezone.localdate(),
        )
        response = client_for(patient).get(f"{BASE}/export")
        assert response.status_code == 200
        assert "attachment" in response["Content-Disposition"]
        payload = json.loads(response.content)
        assert payload["account"]["email"] == patient.email
        references = [row["reference"] for row in payload["appointments"]]
        assert references == [appointment.reference]
        assert payload["payments"][0]["amount_kes"] == "4700.00"
        assert AuditEvent.objects.filter(action="privacy.data_exported").exists()

    def test_anonymous_cannot_export(self):
        assert APIClient().get(f"{BASE}/export").status_code == 401


class TestOperations:
    def test_patient_cannot_answer(self, patient, appointment):
        row = DataSubjectRequest.objects.create(
            reference="DSR-261214-BBBB",
            user=patient,
            request_type="export",
            details="",
            due_at=timezone.now() + timedelta(days=30),
        )
        response = client_for(patient).post(
            f"{BASE}/operations/requests/{row.id}/answer",
            {"status": "completed", "note": "Done"},
            format="json",
        )
        assert response.status_code == 403

    def test_admin_answers_with_a_note(self, patient, admin_user):
        row = DataSubjectRequest.objects.create(
            reference="DSR-261214-CCCC",
            user=patient,
            request_type="erasure",
            details="",
            due_at=timezone.now() + timedelta(days=30),
        )
        client = client_for(admin_user)
        refused = client.post(
            f"{BASE}/operations/requests/{row.id}/answer",
            {"status": "completed", "note": ""},
            format="json",
        )
        assert refused.status_code == 400
        response = client.post(
            f"{BASE}/operations/requests/{row.id}/answer",
            {"status": "completed", "note": "Account closed; clinical records kept by law."},
            format="json",
        )
        assert response.status_code == 200, response.data
        row.refresh_from_db()
        assert row.status == "completed"
        assert row.handled_by == admin_user
        assert row.completed_at is not None
        assert AuditEvent.objects.filter(action="privacy.request_answered").exists()

    def test_admin_lists_open_requests(self, patient, admin_user):
        DataSubjectRequest.objects.create(
            reference="DSR-261214-DDDD",
            user=patient,
            request_type="export",
            details="",
            due_at=timezone.now() + timedelta(days=30),
        )
        response = client_for(admin_user).get(f"{BASE}/operations/requests?status=received")
        assert response.status_code == 200
        assert len(response.data) == 1
        assert response.data[0]["user_email"] == patient.email
