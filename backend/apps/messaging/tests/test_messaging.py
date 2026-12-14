from datetime import timedelta
from decimal import Decimal

import pytest
from django.core import mail
from django.test import override_settings
from django.utils import timezone
from rest_framework.test import APIClient

from apps.accounts.tokens import issue_tokens
from apps.bookings.models import Appointment
from apps.catalogue.models import Service, ServiceArea, ServiceCategory
from apps.messaging.models import MessageTemplate, OutboundMessage
from apps.messaging.services import deliver_message, queue_message, visit_reminders
from apps.messaging.sms import SmsTemporaryError
from apps.notifications.models import NotificationPreference
from apps.patients.models import CareRecipient, ensure_patient_profile

pytestmark = pytest.mark.django_db

BASE = "/api/v1/messaging"
NOTIFICATIONS = "/api/v1/notifications"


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
def area(db):
    return ServiceArea.objects.create(
        name="Westlands", sub_county="Westlands", delivery_fee_kes=Decimal("200")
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
        price_kes=Decimal("4500"),
    )


@pytest.fixture
def appointment(patient, service, area):
    ensure_patient_profile(patient)
    recipient = CareRecipient.objects.get(owner=patient, is_self=True)
    return Appointment.objects.create(
        reference="NHC-261213-MSG001",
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
def admin_client(admin_user):
    return client_for(admin_user)


@pytest.fixture
def patient_client(patient):
    return client_for(patient)


class TestTemplates:
    def test_templates_are_seeded_and_sms_is_short(self):
        assert MessageTemplate.objects.count() == 12
        for template in MessageTemplate.objects.filter(channel="sms"):
            assert len(template.body) <= 320
        assert MessageTemplate.objects.filter(channel="email", subject="").count() == 0


class TestBookingMessages:
    def test_booking_queues_email_and_skips_unconfigured_sms(
        self, django_capture_on_commit_callbacks, authenticated, patient, service, area
    ):
        with django_capture_on_commit_callbacks(execute=True):
            response = authenticated.post(
            "/api/v1/bookings/",
            {
                "service": service.slug,
                "recipient_id": str(CareRecipient.objects.get(owner=patient, is_self=True).id),
                "area_id": str(area.id),
                "address_line1": "12 Riverside Drive",
                "contact_phone": "0722 000 111",
                "scheduled_date": future_date().isoformat(),
                "time_window": "morning",
                "patient_notes": "The client is HIV positive. Please keep this private.",
                "consent_to_care": True,
                "consent_to_share": True,
            },
                format="json",
            )
        assert response.status_code == 201, response.data
        messages = OutboundMessage.objects.filter(appointment__reference=response.data["reference"])
        email = messages.get(channel="email")
        sms = messages.get(channel="sms")
        assert email.status in ("queued", "sent")
        assert email.to_address == patient.email
        assert response.data["reference"] in email.subject
        assert "{{" not in email.subject
        assert "{{" not in email.body
        assert sms.status == "skipped"
        assert "not configured" in sms.last_error.lower()
        # No clinical text may leave the platform.
        for message in messages:
            assert "HIV" not in message.body
            assert "Please keep this private" not in message.body

    def test_email_delivery_is_logged(self, patient, appointment):
        rows = queue_message(
            user=patient,
            kind="booking_received",
            context={"reference": appointment.reference},
            appointment=appointment,
            phone=appointment.contact_phone,
        )
        email = next(row for row in rows if row.channel == "email")
        delivered = deliver_message(email)
        assert delivered.status == "sent"
        assert delivered.attempts == 1
        assert delivered.sent_at is not None
        assert len(mail.outbox) == 1
        assert appointment.reference in mail.outbox[0].body
        html = mail.outbox[0].alternatives[0][0]
        assert mail.outbox[0].alternatives[0][1] == "text/html"
        assert "<!doctype html>" in html
        assert "Nurture Homecare" in html
        # The plain-text signature is not repeated under the designed footer.
        assert html.count("Please do not reply to this email.") == 1

    def test_preference_blocks_channels(self, patient, appointment):
        preference = NotificationPreference.for_user(patient)
        preference.email_enabled = False
        preference.sms_enabled = False
        preference.save()
        rows = queue_message(
            user=patient,
            kind="booking_received",
            context={"reference": appointment.reference},
            appointment=appointment,
        )
        assert rows
        assert all(row.status == "suppressed" for row in rows)
        assert all("turned off" in row.last_error for row in rows)

    def test_sms_failure_retries_then_sends(self, monkeypatch, patient, appointment):
        rows = queue_message(
            user=patient,
            kind="booking_received",
            context={"reference": appointment.reference},
            appointment=appointment,
            phone=appointment.contact_phone,
            channels=("sms",),
        )
        sms = rows[0]
        settings_kwargs = {
            "SMS_GATEWAY_URL": "https://sms.example.test/send",
            "SMS_API_KEY": "test-key",
        }

        def fail(**_kwargs):
            raise SmsTemporaryError("gateway timeout")

        with override_settings(**settings_kwargs):
            monkeypatch.setattr("apps.messaging.services.send_sms", fail)
            first = deliver_message(sms)
        assert first.status == "queued"
        assert first.attempts == 1
        assert first.next_attempt_at is not None
        assert "timeout" in first.last_error

        with override_settings(**settings_kwargs):
            monkeypatch.setattr(
                "apps.messaging.services.send_sms", lambda **_kwargs: "sms-ref-123"
            )
            second = deliver_message(sms, now=timezone.now() + timedelta(hours=1))
        assert second.status == "sent"
        assert second.provider_reference == "sms-ref-123"
        assert second.attempts == 2

    def test_sms_gives_up_after_max_attempts(self, monkeypatch, patient, appointment):
        rows = queue_message(
            user=patient,
            kind="booking_received",
            context={"reference": appointment.reference},
            appointment=appointment,
            phone=appointment.contact_phone,
            channels=("sms",),
        )
        sms = rows[0]

        def fail(**_kwargs):
            raise SmsTemporaryError("gateway timeout")

        with override_settings(
            SMS_GATEWAY_URL="https://sms.example.test/send", SMS_API_KEY="test-key"
        ):
            monkeypatch.setattr("apps.messaging.services.send_sms", fail)
            for attempt in range(1, 5):
                deliver_message(sms, now=timezone.now() + timedelta(days=attempt))
        sms.refresh_from_db()
        assert sms.status == "failed"
        assert sms.attempts == 4


class TestReminders:
    def test_reminder_is_queued_once(self, settings, patient, appointment):
        settings.REMINDER_LEAD_HOURS = 100
        first = visit_reminders()
        assert first["queued"] == 1
        second = visit_reminders()
        assert second["queued"] == 0
        assert OutboundMessage.objects.filter(kind="visit_reminder").count() == 2

    def test_reminder_respects_preference(self, settings, patient, appointment):
        settings.REMINDER_LEAD_HOURS = 100
        preference = NotificationPreference.for_user(patient)
        preference.visit_reminders = False
        preference.save()
        visit_reminders()
        rows = OutboundMessage.objects.filter(kind="visit_reminder")
        assert rows.exists()
        assert all(row.status == "suppressed" for row in rows)


class TestAdminMessaging:
    def test_delivery_log_is_paged_and_retryable(self, admin_client, patient, appointment):
        queue_message(
            user=patient,
            kind="booking_received",
            context={"reference": appointment.reference},
            appointment=appointment,
        )
        response = admin_client.get(f"{BASE}/deliveries")
        assert response.status_code == 200
        assert response.data["count"] >= 2
        message_id = response.data["results"][0]["id"]
        retry = admin_client.post(f"{BASE}/deliveries/{message_id}/retry")
        assert retry.status_code == 200

    def test_patient_cannot_read_delivery_log(self, patient_client):
        assert patient_client.get(f"{BASE}/deliveries").status_code == 403

    def test_run_reminders_from_dashboard(self, settings, admin_client, appointment):
        settings.REMINDER_LEAD_HOURS = 100
        response = admin_client.post(f"{BASE}/reminders/run")
        assert response.status_code == 200
        assert response.data["queued"] == 1

    def test_template_edit_rejects_unknown_placeholder(self, admin_client):
        template = MessageTemplate.objects.get(key="booking_received", channel="sms")
        response = admin_client.patch(
            f"{BASE}/templates/{template.id}",
            {"body": "Hello {{ first_name }} {{ diagnoses }}"},
            format="json",
        )
        assert response.status_code == 400
        assert "body" in response.data["error"]["details"]

    def test_template_edit_rejects_long_sms(self, admin_client):
        template = MessageTemplate.objects.get(key="booking_received", channel="sms")
        response = admin_client.patch(
            f"{BASE}/templates/{template.id}", {"body": "x" * 321}, format="json"
        )
        assert response.status_code == 400


class TestPreferences:
    def test_defaults_are_on(self, patient_client):
        response = patient_client.get(f"{NOTIFICATIONS}/preferences")
        assert response.status_code == 200
        assert response.data["email_enabled"] is True
        assert response.data["sms_enabled"] is True
        assert response.data["visit_reminders"] is True

    def test_can_turn_channels_off(self, patient_client, patient):
        response = patient_client.put(
            f"{NOTIFICATIONS}/preferences",
            {
                "email_enabled": False,
                "sms_enabled": True,
                "visit_reminders": False,
                "appointment_updates": True,
            },
            format="json",
        )
        assert response.status_code == 200
        preference = NotificationPreference.objects.get(user=patient)
        assert preference.email_enabled is False
        assert preference.visit_reminders is False

    def test_preferences_are_private(self, patient_client, admin_user):
        response = patient_client.get(f"{NOTIFICATIONS}/preferences")
        assert response.data["email_enabled"] is True
        assert not NotificationPreference.objects.filter(user=admin_user).exists()


class TestServiceAreaRules:
    def test_pin_outside_area_is_refused(self, authenticated, patient, service, area):
        area.latitude = Decimal("-1.265900")
        area.longitude = Decimal("36.802800")
        area.radius_km = Decimal("4.00")
        area.save()
        response = authenticated.post(
            "/api/v1/bookings/",
            {
                "service": service.slug,
                "recipient_id": str(CareRecipient.objects.get(owner=patient, is_self=True).id),
                "area_id": str(area.id),
                "address_line1": "12 Riverside Drive",
                "contact_phone": "0722 000 111",
                "scheduled_date": future_date().isoformat(),
                "time_window": "morning",
                "latitude": "-1.400000",
                "longitude": "36.900000",
                "consent_to_care": True,
                "consent_to_share": True,
            },
            format="json",
        )
        assert response.status_code == 400
        assert "area_id" in response.data["error"]["details"]

    def test_pin_inside_area_is_stored(self, authenticated, patient, service, area):
        area.latitude = Decimal("-1.265900")
        area.longitude = Decimal("36.802800")
        area.radius_km = Decimal("4.00")
        area.save()
        response = authenticated.post(
            "/api/v1/bookings/",
            {
                "service": service.slug,
                "recipient_id": str(CareRecipient.objects.get(owner=patient, is_self=True).id),
                "area_id": str(area.id),
                "address_line1": "12 Riverside Drive",
                "contact_phone": "0722 000 111",
                "scheduled_date": future_date().isoformat(),
                "time_window": "morning",
                "latitude": "-1.266000",
                "longitude": "36.803000",
                "consent_to_care": True,
                "consent_to_share": True,
            },
            format="json",
        )
        assert response.status_code == 201, response.data
        assert response.data["latitude"] == "-1.266000"
        assert response.data["navigation_url"].startswith("https://www.google.com/maps/dir/")
        appointment = Appointment.objects.get(reference=response.data["reference"])
        assert appointment.latitude == Decimal("-1.266000")

    def test_half_a_pin_is_refused(self, authenticated, patient, service, area):
        response = authenticated.post(
            "/api/v1/bookings/",
            {
                "service": service.slug,
                "recipient_id": str(CareRecipient.objects.get(owner=patient, is_self=True).id),
                "area_id": str(area.id),
                "address_line1": "12 Riverside Drive",
                "contact_phone": "0722 000 111",
                "scheduled_date": future_date().isoformat(),
                "time_window": "morning",
                "latitude": "-1.266000",
                "consent_to_care": True,
                "consent_to_share": True,
            },
            format="json",
        )
        assert response.status_code == 400

    def test_admin_cannot_set_radius_without_centre(self, admin_client):
        response = admin_client.post(
            "/api/v1/operations/areas",
            {"name": "Ngong", "sub_county": "Kajiado", "delivery_fee_kes": "500", "radius_km": "5"},
            format="json",
        )
        assert response.status_code == 400
        assert "latitude" in response.data["error"]["details"]

    def test_nurse_navigation_link(self, patient, nurse, service, area):
        from apps.nurses.models import NurseProfile
        from apps.visits.models import Visit

        ensure_patient_profile(patient)
        NurseProfile.objects.get_or_create(
            user=nurse, defaults={"registration_number": "NCK-002"}
        )
        appointment = Appointment.objects.create(
            reference="NHC-261213-NAV001",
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
            assigned_nurse=nurse,
            latitude=Decimal("-1.266000"),
            longitude=Decimal("36.803000"),
        )
        Visit.objects.create(appointment=appointment, nurse=nurse)
        client = client_for(nurse)
        response = client.get("/api/v1/nurse/visits/NHC-261213-NAV001")
        assert response.status_code == 200, response.data
        assert response.data["appointment"]["navigation_url"].startswith(
            "https://www.google.com/maps/dir/"
        )
        assert "-1.266000" in response.data["appointment"]["navigation_url"]
