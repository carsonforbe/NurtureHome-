from datetime import timedelta
from decimal import Decimal

import pytest
from django.utils import timezone
from rest_framework.test import APIClient

from apps.accounts.models import UserRole
from apps.accounts.tokens import issue_tokens
from apps.bookings.models import Appointment, AppointmentStatus
from apps.catalogue.models import Service, ServiceArea, ServiceCategory
from apps.nurses.models import (
    CredentialKind,
    CredentialStatus,
    NurseAvailability,
    NurseCredential,
    NurseTimeOff,
)
from apps.patients.models import CareRecipient, ensure_patient_profile
from apps.visits.models import Observation, Visit, VisitConsent
from conftest import make_user

pytestmark = pytest.mark.django_db


def client_for(user):
    access, _refresh, _session = issue_tokens(user, None, amr=("pwd", "totp"))
    client = APIClient()
    client.credentials(HTTP_AUTHORIZATION=f"Bearer {access}")
    return client


def visit_date(days=3):
    value = timezone.localdate() + timedelta(days=days)
    while value.weekday() == 6:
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
        reference="NHC-261212-TEST01",
        owner=patient,
        recipient=recipient,
        service=service,
        service_name=service.name,
        service_slug=service.slug,
        duration_minutes=service.duration_minutes,
        area=area,
        area_name=area.name,
        address_line1="12 Riverside Drive",
        address_line2="Apartment 4",
        address_instructions="Call at the gate.",
        contact_phone="+254722000111",
        scheduled_date=visit_date(),
        time_window="morning",
        price_kes=service.price_kes,
        delivery_fee_kes=area.delivery_fee_kes,
        total_kes=service.price_kes + area.delivery_fee_kes,
        patient_notes="Dressing change on the left leg.",
        consent_confirmed_at=timezone.now(),
        consent_version="2026-12",
    )


def make_verified_nurse(email, name="Nurse Amani", on_date=None):
    nurse = make_user(email, role=UserRole.NURSE, full_name=name)
    nurse.mfa_enabled = True
    nurse.save(update_fields=["mfa_enabled"])
    profile = nurse.nurse_profile
    profile.registration_number = f"NCK-{email[:4]}"
    profile.verified_at = timezone.now()
    profile.is_accepting_visits = True
    profile.save()
    NurseCredential.objects.create(
        profile=profile,
        kind=CredentialKind.NURSING_LICENSE,
        title="Nursing council licence",
        reference_number=f"NCK-{email[:4]}",
        status=CredentialStatus.VERIFIED,
        expires_on=timezone.localdate() + timedelta(days=365),
    )
    NurseAvailability.objects.create(
        profile=profile,
        weekday=(on_date or visit_date()).weekday(),
        start_time="08:00",
        end_time="18:00",
    )
    return nurse


@pytest.fixture
def nurse_user(db):
    return make_verified_nurse("nurse.one@example.com")


@pytest.fixture
def nurse_client(nurse_user):
    return client_for(nurse_user)


@pytest.fixture
def admin_client(admin_user):
    return client_for(admin_user)


def assign(admin_client, appointment, nurse):
    return admin_client.post(
        f"/api/v1/operations/appointments/{appointment.reference}/assign",
        {"nurse_id": str(nurse.id)},
        format="json",
    )


class TestAssignment:
    def test_admin_assigns_requested_visit_and_creates_visit(
        self, admin_client, appointment, nurse_user
    ):
        response = assign(admin_client, appointment, nurse_user)
        assert response.status_code == 200, response.data
        appointment.refresh_from_db()
        assert appointment.status == AppointmentStatus.CONFIRMED
        assert appointment.assigned_nurse == nurse_user
        visit = Visit.objects.get(appointment=appointment)
        assert visit.nurse == nurse_user
        assert visit.status == "scheduled"
        assert response.data["assigned_nurse_name"] == "Nurse Amani"

    def test_patient_and_nurse_cannot_assign(self, authenticated, nurse_client, appointment, nurse_user):
        assert authenticated.post(
            f"/api/v1/operations/appointments/{appointment.reference}/assign",
            {"nurse_id": str(nurse_user.id)},
            format="json",
        ).status_code == 403
        assert nurse_client.post(
            f"/api/v1/operations/appointments/{appointment.reference}/assign",
            {"nurse_id": str(nurse_user.id)},
            format="json",
        ).status_code == 403

    def test_unverified_nurse_is_rejected(self, admin_client, appointment):
        unverified = make_user("new.nurse@example.com", role=UserRole.NURSE)
        response = assign(admin_client, appointment, unverified)
        assert response.status_code == 409
        assert response.data["error"]["code"] == "nurse_not_assignable"

    def test_nurse_without_availability_is_rejected(self, admin_client, appointment, nurse_user):
        NurseAvailability.objects.filter(profile__user=nurse_user).delete()
        response = assign(admin_client, appointment, nurse_user)
        assert response.status_code == 409
        assert response.data["error"]["code"] == "nurse_not_available"

    def test_time_off_blocks_assignment(self, admin_client, appointment, nurse_user):
        NurseTimeOff.objects.create(
            profile=nurse_user.nurse_profile,
            start_date=appointment.scheduled_date,
            end_date=appointment.scheduled_date,
            reason="Training",
        )
        response = assign(admin_client, appointment, nurse_user)
        assert response.status_code == 409
        assert response.data["error"]["code"] == "nurse_not_available"

    def test_nurse_cannot_be_double_booked(self, admin_client, appointment, nurse_user, service, area, patient):
        assert assign(admin_client, appointment, nurse_user).status_code == 200
        second = Appointment.objects.create(
            reference="NHC-261212-TEST02",
            owner=patient,
            recipient=appointment.recipient,
            service=service,
            service_name=service.name,
            service_slug=service.slug,
            duration_minutes=service.duration_minutes,
            area=area,
            area_name=area.name,
            address_line1="14 Riverside Drive",
            contact_phone="+254722000111",
            scheduled_date=appointment.scheduled_date,
            time_window="morning",
            price_kes=service.price_kes,
            total_kes=service.price_kes,
            consent_confirmed_at=timezone.now(),
            consent_version="2026-12",
        )
        response = assign(admin_client, second, nurse_user)
        assert response.status_code == 409
        assert response.data["error"]["code"] == "nurse_double_booked"

    def test_reassignment_is_allowed_before_start_only(
        self, admin_client, appointment, nurse_user
    ):
        second_nurse = make_verified_nurse("nurse.two@example.com", "Nurse Zawadi")
        assert assign(admin_client, appointment, nurse_user).status_code == 200
        response = assign(admin_client, appointment, second_nurse)
        assert response.status_code == 200, response.data
        assert Visit.objects.get(appointment=appointment).nurse == second_nurse

        visit = Visit.objects.get(appointment=appointment)
        visit.status = "in_progress"
        visit.save(update_fields=["status"])
        blocked = assign(admin_client, appointment, nurse_user)
        assert blocked.status_code == 409
        assert blocked.data["error"]["code"] == "visit_already_started"

    def test_operations_list_is_admin_only(self, authenticated, admin_client, appointment):
        assert authenticated.get("/api/v1/operations/appointments").status_code == 403
        response = admin_client.get("/api/v1/operations/appointments")
        assert response.status_code == 200
        assert response.data["results"][0]["reference"] == appointment.reference


class TestNurseVisitAccess:
    def test_nurse_sees_only_own_visits(self, admin_client, appointment, nurse_user, nurse_client):
        assert assign(admin_client, appointment, nurse_user).status_code == 200
        other = make_verified_nurse("nurse.other@example.com", "Nurse Other")
        other_client = client_for(other)

        assert nurse_client.get("/api/v1/nurse/visits").status_code == 200
        assert len(nurse_client.get("/api/v1/nurse/visits").data) == 1
        assert other_client.get("/api/v1/nurse/visits").data == []
        assert other_client.get(
            f"/api/v1/nurse/visits/{appointment.reference}"
        ).status_code == 404

    def test_patient_cannot_open_nurse_visit(self, authenticated, admin_client, appointment, nurse_user):
        assign(admin_client, appointment, nurse_user)
        assert authenticated.get(
            f"/api/v1/nurse/visits/{appointment.reference}"
        ).status_code == 403

    def test_summary_is_limited_to_authorised_visit_details(
        self, admin_client, appointment, nurse_user, nurse_client
    ):
        assign(admin_client, appointment, nurse_user)
        response = nurse_client.get(f"/api/v1/nurse/visits/{appointment.reference}")
        assert response.status_code == 200, response.data
        assert response.data["patient"]["full_name"] == appointment.recipient.full_name
        assert response.data["appointment"]["address_line1"] == "12 Riverside Drive"
        assert response.data["appointment"]["patient_notes"] == "Dressing change on the left leg."
        assert response.data["appointment"]["booking_consent_version"] == "2026-12"
        assert "patient@example.com" not in str(response.data)
        assert "password" not in str(response.data).lower()

    def test_patient_appointment_shows_nurse_but_not_clinical_notes(
        self, authenticated, admin_client, appointment, nurse_user
    ):
        assign(admin_client, appointment, nurse_user)
        response = authenticated.get("/api/v1/bookings/")
        assert response.status_code == 200
        item = response.data[0]
        assert item["nurse_name"] == "Nurse Amani"
        assert item["visit_status"] == "scheduled"
        assert "summary" not in item
        assert "observations" not in item


class TestVisitWorkflow:
    def test_full_visit_flow_requires_consent_and_summary(
        self, admin_client, appointment, nurse_user, nurse_client
    ):
        assign(admin_client, appointment, nurse_user)
        url = f"/api/v1/nurse/visits/{appointment.reference}"

        started = nurse_client.post(
            f"{url}/status",
            {"status": "in_progress", "summary": "Patient reviewed at home. Dressing checked."},
            format="json",
        )
        assert started.status_code == 200, started.data
        assert started.data["started_at"] is not None

        no_consent = nurse_client.post(
            f"{url}/status",
            {"status": "completed", "patient_present": True},
            format="json",
        )
        assert no_consent.status_code == 409
        assert no_consent.data["error"]["code"] == "treatment_consent_required"

        consent = nurse_client.post(
            f"{url}/consent",
            {
                "kind": "treatment",
                "granted": True,
                "method": "verbal",
                "granted_by_name": appointment.recipient.full_name,
                "relationship": "self",
            },
            format="json",
        )
        assert consent.status_code == 201, consent.data

        completed = nurse_client.post(
            f"{url}/status",
            {"status": "completed", "patient_present": True},
            format="json",
        )
        assert completed.status_code == 200, completed.data
        assert completed.data["status"] == "completed"
        appointment.refresh_from_db()
        assert appointment.status == AppointmentStatus.COMPLETED

    def test_completion_needs_a_summary(self, admin_client, appointment, nurse_user, nurse_client):
        assign(admin_client, appointment, nurse_user)
        url = f"/api/v1/nurse/visits/{appointment.reference}"
        nurse_client.post(f"{url}/status", {"status": "in_progress"}, format="json")
        nurse_client.post(
            f"{url}/consent",
            {
                "kind": "treatment",
                "granted": True,
                "method": "verbal",
                "granted_by_name": "Njeri Wambui",
            },
            format="json",
        )
        response = nurse_client.post(
            f"{url}/status", {"status": "completed", "patient_present": True}, format="json"
        )
        assert response.status_code == 400
        assert response.data["error"]["code"] == "summary_required"

    def test_missed_visit_requires_reason_and_closes_record(
        self, admin_client, appointment, nurse_user, nurse_client
    ):
        assign(admin_client, appointment, nurse_user)
        url = f"/api/v1/nurse/visits/{appointment.reference}"
        no_reason = nurse_client.post(f"{url}/status", {"status": "missed"}, format="json")
        assert no_reason.status_code == 400
        missed = nurse_client.post(
            f"{url}/status",
            {"status": "missed", "missed_reason": "Patient was admitted to hospital."},
            format="json",
        )
        assert missed.status_code == 200, missed.data
        appointment.refresh_from_db()
        assert appointment.status == AppointmentStatus.MISSED
        assert nurse_client.post(
            f"{url}/observations",
            {"observations": [{"kind": "pulse", "value": "80"}]},
            format="json",
        ).status_code == 409

    def test_invalid_transition_is_rejected(self, admin_client, appointment, nurse_user, nurse_client):
        assign(admin_client, appointment, nurse_user)
        url = f"/api/v1/nurse/visits/{appointment.reference}"
        response = nurse_client.post(f"{url}/status", {"status": "completed"}, format="json")
        assert response.status_code == 409
        assert response.data["error"]["code"] == "invalid_visit_transition"


class TestObservationsAndConsent:
    def test_observations_are_recorded_with_units_and_ranges(
        self, admin_client, appointment, nurse_user, nurse_client
    ):
        assign(admin_client, appointment, nurse_user)
        url = f"/api/v1/nurse/visits/{appointment.reference}/observations"
        response = nurse_client.post(
            url,
            {
                "observations": [
                    {"kind": "temperature", "value": "36.8"},
                    {"kind": "systolic_bp", "value": "120"},
                    {"kind": "diastolic_bp", "value": "80"},
                    {"kind": "note", "notes": "Dressing clean and dry."},
                ]
            },
            format="json",
        )
        assert response.status_code == 201, response.data
        assert len(response.data) == 4
        units = {item["kind"]: item["unit"] for item in response.data}
        assert units["temperature"] == "°C"
        assert units["systolic_bp"] == "mmHg"
        assert Observation.objects.filter(visit__appointment=appointment).count() == 4

    def test_impossible_values_and_duplicate_kinds_are_rejected(
        self, admin_client, appointment, nurse_user, nurse_client
    ):
        assign(admin_client, appointment, nurse_user)
        url = f"/api/v1/nurse/visits/{appointment.reference}/observations"
        too_hot = nurse_client.post(
            url, {"observations": [{"kind": "temperature", "value": "60"}]}, format="json"
        )
        assert too_hot.status_code == 400
        duplicate = nurse_client.post(
            url,
            {
                "observations": [
                    {"kind": "pulse", "value": "80"},
                    {"kind": "pulse", "value": "82"},
                ]
            },
            format="json",
        )
        assert duplicate.status_code == 400

    def test_consent_cannot_be_recorded_twice(
        self, admin_client, appointment, nurse_user, nurse_client
    ):
        assign(admin_client, appointment, nurse_user)
        url = f"/api/v1/nurse/visits/{appointment.reference}/consent"
        body = {
            "kind": "treatment",
            "granted": True,
            "method": "written",
            "granted_by_name": "Njeri Wambui",
        }
        assert nurse_client.post(url, body, format="json").status_code == 201
        duplicate = nurse_client.post(url, body, format="json")
        assert duplicate.status_code == 409
        assert duplicate.data["error"]["code"] == "consent_already_recorded"

    def test_refused_consent_blocks_completion(
        self, admin_client, appointment, nurse_user, nurse_client
    ):
        assign(admin_client, appointment, nurse_user)
        url = f"/api/v1/nurse/visits/{appointment.reference}"
        nurse_client.post(
            f"{url}/consent",
            {
                "kind": "treatment",
                "granted": False,
                "method": "verbal",
                "granted_by_name": "Njeri Wambui",
                "note": "Patient declined the procedure.",
            },
            format="json",
        )
        nurse_client.post(
            f"{url}/status",
            {"status": "in_progress", "summary": "Patient declined the procedure after review."},
            format="json",
        )
        response = nurse_client.post(
            f"{url}/status", {"status": "completed", "patient_present": True}, format="json"
        )
        assert response.status_code == 409
        assert response.data["error"]["code"] == "treatment_consent_required"
