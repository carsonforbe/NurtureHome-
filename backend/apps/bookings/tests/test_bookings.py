from datetime import timedelta
from decimal import Decimal

import pytest
from django.test import override_settings
from django.utils import timezone
from rest_framework.test import APIClient

from apps.accounts.models import User
from apps.bookings.models import Appointment
from apps.catalogue.models import Service, ServiceArea, ServiceCategory
from apps.patients.models import CareRecipient
from conftest import make_user

pytestmark = pytest.mark.django_db


@pytest.fixture
def area(db):
    return ServiceArea.objects.create(
        name="Westlands", sub_county="Westlands", delivery_fee_kes=Decimal("200.00")
    )


@pytest.fixture
def service(db):
    return Service.objects.create(
        name="Home nursing visit",
        slug="home-nursing-visit",
        category=ServiceCategory.NURSING,
        summary="Nursing care at home.",
        description="A registered nurse visits.",
        duration_minutes=90,
        price_kes=Decimal("4500.00"),
    )


def booking_date(days=3):
    value = timezone.localdate() + timedelta(days=days)
    while value.weekday() == 6:
        value += timedelta(days=1)
    return value


def self_recipient(user):
    return CareRecipient.objects.get(owner=user, is_self=True)


def payload(patient, service, area, **overrides):
    data = {
        "service": service.slug,
        "recipient_id": str(self_recipient(patient).id),
        "area_id": str(area.id),
        "address_line1": "12 Riverside Drive, Apartment 4",
        "address_line2": "Near the small shopping centre",
        "address_instructions": "Call on arrival at the gate.",
        "contact_phone": "0722 000 111",
        "scheduled_date": booking_date().isoformat(),
        "time_window": "morning",
        "patient_notes": "Please bring dressing supplies.",
        "consent_to_care": True,
        "consent_to_share": True,
    }
    data.update(overrides)
    return data


def login_as(email, password="StrongPass!2345"):
    client = APIClient()
    response = client.post(
        "/api/v1/auth/login", {"email": email, "password": password}, format="json"
    )
    assert response.status_code == 200, response.data
    client.credentials(HTTP_AUTHORIZATION=f"Bearer {response.data['access']}")
    return client


class TestBookingCreation:
    def test_booking_snapshots_server_prices(self, authenticated, patient, service, area):
        response = authenticated.post(
            "/api/v1/bookings/",
            {**payload(patient, service, area), "price_kes": "1.00", "total_kes": "1.00"},
            format="json",
        )
        assert response.status_code == 201, response.data
        assert response.data["price_kes"] == "4500.00"
        assert response.data["delivery_fee_kes"] == "200.00"
        assert response.data["total_kes"] == "4700.00"
        assert response.data["status"] == "requested"
        assert response.data["reference"].startswith("NHC-")
        appointment = Appointment.objects.get(reference=response.data["reference"])
        assert appointment.consent_confirmed_at is not None
        assert appointment.service_name == service.name
        assert appointment.area_name == area.name

    def test_consent_is_required(self, authenticated, patient, service, area):
        data = payload(patient, service, area)
        data.pop("consent_to_share")
        response = authenticated.post("/api/v1/bookings/", data, format="json")
        assert response.status_code == 400
        assert "consent_to_share" in response.data["error"]["details"]
        assert Appointment.objects.count() == 0

    def test_uncovered_area_is_rejected(self, authenticated, patient, service):
        inactive = ServiceArea.objects.create(name="Far away", is_active=False)
        response = authenticated.post(
            "/api/v1/bookings/", payload(patient, service, inactive), format="json"
        )
        assert response.status_code == 400
        assert "area_id" in response.data["error"]["details"]

    def test_inactive_service_is_rejected(self, authenticated, patient, service, area):
        service.is_active = False
        service.save(update_fields=["is_active"])
        response = authenticated.post(
            "/api/v1/bookings/", payload(patient, service, area), format="json"
        )
        assert response.status_code == 400

    def test_booking_requires_confirmed_authorisation_for_family(self, authenticated, patient, service, area):
        relative = CareRecipient.objects.create(
            owner=patient,
            full_name="Grace Wambui",
            relationship="parent",
            date_of_birth="1958-02-02",
            authorisation_confirmed_at=None,
        )
        data = payload(patient, service, area, recipient_id=str(relative.id))
        response = authenticated.post("/api/v1/bookings/", data, format="json")
        assert response.status_code == 400
        assert "recipient_id" in response.data["error"]["details"]

    def test_sunday_past_and_far_future_dates_are_rejected(self, authenticated, patient, service, area):
        today = timezone.localdate()
        for index in range(1, 8):
            sunday = today + timedelta(days=index)
            if sunday.weekday() == 6:
                break
        cases = [
            (sunday, "scheduled_date"),
            (today - timedelta(days=1), "scheduled_date"),
            (today + timedelta(days=45), "scheduled_date"),
        ]
        for date, field in cases:
            response = authenticated.post(
                "/api/v1/bookings/",
                payload(patient, service, area, scheduled_date=date.isoformat()),
                format="json",
            )
            assert response.status_code == 400, (date, response.data)
            assert field in response.data["error"]["details"]

    def test_duplicate_booking_is_rejected(self, authenticated, patient, service, area):
        data = payload(patient, service, area)
        assert authenticated.post("/api/v1/bookings/", data, format="json").status_code == 201
        duplicate = authenticated.post("/api/v1/bookings/", data, format="json")
        assert duplicate.status_code == 400
        assert "non_field_errors" in duplicate.data["error"]["details"]

    @override_settings(BOOKING_WINDOW_CAPACITY=1)
    def test_slot_capacity_is_enforced(self, authenticated, patient, service, area):
        first = authenticated.post(
            "/api/v1/bookings/", payload(patient, service, area), format="json"
        )
        assert first.status_code == 201, first.data

        second_patient = make_user("second@example.com")
        second_client = login_as("second@example.com")
        response = second_client.post(
            "/api/v1/bookings/", payload(second_patient, service, area), format="json"
        )
        assert response.status_code == 409
        assert response.data["error"]["code"] == "slot_full"

    def test_nurses_cannot_book(self, api, nurse):
        nurse.mfa_enabled = True
        nurse.save(update_fields=["mfa_enabled"])
        from apps.accounts.tokens import issue_tokens

        access, _refresh, _session = issue_tokens(nurse, None, amr=("pwd", "totp"))
        api.credentials(HTTP_AUTHORIZATION=f"Bearer {access}")
        assert api.get("/api/v1/bookings/").status_code == 403


class TestAvailability:
    def test_availability_lists_open_windows_and_decreases_capacity(self, authenticated, patient, service, area):
        response = authenticated.get("/api/v1/bookings/availability")
        assert response.status_code == 200
        assert response.data["capacity_per_window"] == 2
        assert response.data["days"]
        target = booking_date(days=3)
        day = next(d for d in response.data["days"] if d["date"] == target.isoformat())
        assert day["windows"][0]["remaining"] == 2

        created = authenticated.post(
            "/api/v1/bookings/", payload(patient, service, area), format="json"
        )
        assert created.status_code == 201
        refreshed = authenticated.get("/api/v1/bookings/availability")
        day = next(d for d in refreshed.data["days"] if d["date"] == target.isoformat())
        assert day["windows"][0]["remaining"] == 1


class TestAppointmentManagement:
    def test_patients_only_see_their_own_appointments(self, authenticated, patient, service, area):
        created = authenticated.post(
            "/api/v1/bookings/", payload(patient, service, area), format="json"
        ).data
        other = make_user("other@example.com")
        other_client = login_as("other@example.com")
        assert other_client.get("/api/v1/bookings/").data == []
        assert other_client.get(f"/api/v1/bookings/{created['reference']}").status_code == 404

        mine = authenticated.get("/api/v1/bookings/")
        assert len(mine.data) == 1
        assert mine.data[0]["reference"] == created["reference"]

    def test_cancel_is_owned_and_single_use(self, authenticated, patient, service, area):
        reference = authenticated.post(
            "/api/v1/bookings/", payload(patient, service, area), format="json"
        ).data["reference"]

        response = authenticated.post(
            f"/api/v1/bookings/{reference}/cancel",
            {"reason": "Plans changed"},
            format="json",
        )
        assert response.status_code == 200
        assert response.data["status"] == "cancelled_by_patient"
        assert response.data["cancellation_reason"] == "Plans changed"

        again = authenticated.post(f"/api/v1/bookings/{reference}/cancel", {}, format="json")
        assert again.status_code == 409
        assert again.data["error"]["code"] == "appointment_not_cancellable"

    def test_cancelled_slot_becomes_available_again(self, authenticated, patient, service, area):
        created = authenticated.post(
            "/api/v1/bookings/", payload(patient, service, area), format="json"
        )
        assert created.status_code == 201
        with override_settings(BOOKING_WINDOW_CAPACITY=1):
            authenticated.post(
                f"/api/v1/bookings/{created.data['reference']}/cancel", {}, format="json"
            )
            second_patient = make_user("second@example.com")
            second_client = login_as("second@example.com")
            response = second_client.post(
                "/api/v1/bookings/", payload(second_patient, service, area), format="json"
            )
            assert response.status_code == 201, response.data

    def test_recipient_with_appointment_cannot_be_deleted(self, authenticated, patient, service, area):
        relative = authenticated.post(
            "/api/v1/patients/recipients",
            {
                "full_name": "Grace Wambui",
                "relationship": "parent",
                "date_of_birth": "1958-02-02",
                "phone": "0733 111 222",
                "authorisation_note": "I am her daughter and arrange her care.",
                "consent_to_care": True,
            },
            format="json",
        ).data
        created = authenticated.post(
            "/api/v1/bookings/",
            payload(patient, service, area, recipient_id=relative["id"]),
            format="json",
        )
        assert created.status_code == 201, created.data

        deleted = authenticated.delete(f"/api/v1/patients/recipients/{relative['id']}")
        assert deleted.status_code == 400
        assert deleted.data["error"]["code"] == "recipient_has_appointments"
