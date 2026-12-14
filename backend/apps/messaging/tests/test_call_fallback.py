"""Tests for the call fallback: a tel: number instead of, or beside, a text message."""
from datetime import timedelta
from decimal import Decimal

import pytest
from django.test import override_settings
from django.utils import timezone
from rest_framework.test import APIClient

from apps.accounts.tokens import issue_tokens
from apps.bookings.models import Appointment
from apps.catalogue.models import Service, ServiceArea, ServiceCategory
from apps.messaging.phone import call_link, dial_number
from apps.patients.models import CareRecipient, ensure_patient_profile

pytestmark = pytest.mark.django_db

BOOKINGS = "/api/v1/bookings/"
PREFERENCES = "/api/v1/notifications/preferences"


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
    service = Service.objects.create(
        name="Home nursing visit",
        slug="home-nursing-visit",
        category=ServiceCategory.NURSING,
        summary="Nursing care at home.",
        description="A registered nurse visits.",
        duration_minutes=90,
        price_kes=Decimal("4500"),
    )
    area = ServiceArea.objects.create(
        name="Westlands", sub_county="Westlands", delivery_fee_kes=Decimal("200")
    )
    ensure_patient_profile(patient)
    return Appointment.objects.create(
        reference="NHC-261214-CALL001",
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


class TestDialNumber:
    @pytest.mark.parametrize(
        "stored,expected",
        [
            ("+254 712 345 678", "+254712345678"),
            ("0712 345 678", "+254712345678"),
            ("254712345678", "+254712345678"),
            ("00254712345678", "+254712345678"),
            ("0722000111", "+254722000111"),
            ("", ""),
            ("   ", ""),
            ("not a number", ""),
            ("12345", ""),
        ],
    )
    def test_dial_number(self, stored, expected):
        assert dial_number(stored) == expected

    def test_call_link(self):
        assert call_link("0712 345 678") == "tel:+254712345678"
        assert call_link("") == ""


class TestAppointmentCallNumbers:
    def test_owner_sees_nurse_number_only_after_assignment(self, patient, nurse, appointment):
        client = client_for(patient)
        before = client.get(BOOKINGS)
        assert before.status_code == 200, before.data
        row = before.data[0]
        assert row["nurse_phone"] == ""
        assert row["office_phone"].startswith("+")

        appointment.assigned_nurse = nurse
        appointment.save(update_fields=["assigned_nurse"])
        after = client.get(BOOKINGS)
        row = after.data[0]
        assert row["nurse_name"] == "Nurse Amani"
        assert row["nurse_phone"] == "+254712345678"
        assert row["office_phone"]
        assert dial_number(row["office_phone"]) == row["office_phone"]

    @override_settings(OFFICE_PHONE="0712 000 111")
    def test_office_number_follows_the_setting(self, patient, appointment):
        row = client_for(patient).get(BOOKINGS).data[0]
        assert row["office_phone"] == "+254712000111"

    def test_another_patient_cannot_read_the_numbers(self, appointment, nurse):
        appointment.assigned_nurse = nurse
        appointment.save(update_fields=["assigned_nurse"])
        from apps.accounts.models import User, UserRole

        other = User.objects.create_user(
            email="other@example.com",
            password="StrongPass!2345",
            full_name="Other Person",
            phone="+254733000222",
            role=UserRole.PATIENT,
        )
        response = client_for(other).get(BOOKINGS)
        assert response.status_code == 200
        assert response.data == []


class TestPreferenceSmsState:
    def test_sms_is_reported_as_unavailable_without_a_gateway(self, patient):
        response = client_for(patient).get(PREFERENCES)
        assert response.status_code == 200
        assert response.data["sms_available"] is False
        assert response.data["support_phone"].startswith("+254")

    @override_settings(SMS_GATEWAY_URL="https://sms.example.test/send", SMS_API_KEY="key")
    def test_sms_is_reported_as_available_with_a_gateway(self, patient):
        assert client_for(patient).get(PREFERENCES).data["sms_available"] is True
