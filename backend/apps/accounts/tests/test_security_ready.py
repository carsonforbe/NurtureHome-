import re

import pyotp
import pytest
from django.core import mail
from django.utils import timezone
from rest_framework.test import APIClient

from apps.accounts import mfa
from apps.accounts.models import EmailVerificationToken, User
from apps.accounts.tokens import issue_tokens
from apps.audit.models import AuditEvent
from apps.messaging.models import OutboundMessage
from conftest import make_user

pytestmark = pytest.mark.django_db

BASE = "/api/v1/auth"


def client_for(user):
    access, _refresh, _session = issue_tokens(user, None, amr=("pwd", "totp"))
    client = APIClient()
    client.credentials(HTTP_AUTHORIZATION=f"Bearer {access}")
    return client


def token_from_mail(index=-1):
    body = mail.outbox[index].body
    match = re.search(r"token=([A-Za-z0-9:._-]+)", body)
    assert match, body
    return match.group(1)


class TestEmailVerification:
    def test_registration_sends_a_single_use_link(self, api):
        response = api.post(
            f"{BASE}/register",
            {
                "email": "new.patient@example.com",
                "full_name": "New Patient",
                "phone": "0712 345 678",
                "password": "StrongPass!2345",
                "accepted_terms": True,
            },
            format="json",
        )
        assert response.status_code == 201, response.data
        assert response.data["user"]["email_verified"] is False
        assert len(mail.outbox) == 1
        assert "confirm" in mail.outbox[0].subject.lower()
        token = token_from_mail()

        verified = api.post(f"{BASE}/email/verify", {"token": token}, format="json")
        assert verified.status_code == 200, verified.data
        assert verified.data["verified"] is True
        user = User.objects.get(email="new.patient@example.com")
        assert user.email_verified is True

        reused = api.post(f"{BASE}/email/verify", {"token": token}, format="json")
        assert reused.status_code == 400
        assert reused.data["error"]["code"] == "invalid_verification_token"
        assert AuditEvent.objects.filter(action="auth.email_verified").exists()

    def test_bad_token_is_refused(self, api):
        response = api.post(f"{BASE}/email/verify", {"token": "not-a-token"}, format="json")
        assert response.status_code == 400

    def test_resend_replaces_the_previous_link(self, patient):
        client = client_for(patient)
        first = client.post(f"{BASE}/email/resend")
        assert first.status_code == 202
        assert EmailVerificationToken.objects.filter(user=patient, used_at__isnull=True).count() == 1
        old_token = token_from_mail()

        second = client.post(f"{BASE}/email/resend")
        assert second.status_code == 202
        assert EmailVerificationToken.objects.filter(user=patient, used_at__isnull=True).count() == 1
        reused = APIClient().post(f"{BASE}/email/verify", {"token": old_token}, format="json")
        assert reused.status_code == 400

    def test_verified_account_is_not_emailed_again(self, patient):
        patient.email_verified_at = timezone.now()
        patient.save(update_fields=["email_verified_at"])
        client = client_for(patient)
        before = len(mail.outbox)
        response = client.post(f"{BASE}/email/resend")
        assert response.status_code == 200
        assert response.data["email_verified"] is True
        assert len(mail.outbox) == before


class TestRecoveryCodeRotation:
    def setUpUser(self, user):
        secret = mfa.generate_secret()
        device = mfa.create_device(user, secret)
        mfa.confirm_device(device)
        user.refresh_from_db()
        return secret

    def test_rotation_replaces_every_code(self, patient):
        secret = self.setUpUser(patient)
        client = client_for(patient)
        response = client.post(
            f"{BASE}/mfa/recovery-codes",
            {"password": "StrongPass!2345", "code": pyotp.TOTP(secret).now()},
            format="json",
        )
        assert response.status_code == 200, response.data
        assert len(response.data["recovery_codes"]) == 8
        assert AuditEvent.objects.filter(action="auth.mfa_recovery_rotated").exists()

    def test_wrong_password_is_refused(self, patient):
        secret = self.setUpUser(patient)
        client = client_for(patient)
        response = client.post(
            f"{BASE}/mfa/recovery-codes",
            {"password": "wrong-password", "code": pyotp.TOTP(secret).now()},
            format="json",
        )
        assert response.status_code == 400
        assert response.data["error"]["code"] == "invalid_password"

    def test_requires_a_second_factor(self, patient):
        client = client_for(patient)
        response = client.post(
            f"{BASE}/mfa/recovery-codes",
            {"password": "StrongPass!2345", "code": "123456"},
            format="json",
        )
        assert response.status_code == 400
        assert response.data["error"]["code"] == "mfa_not_enabled"


class TestMessageRetryPrivacy:
    def test_suppressed_message_cannot_be_retried(self, admin_user):
        patient = make_user("opted.out@example.com")
        message = OutboundMessage.objects.create(
            user=patient,
            channel="email",
            kind="booking_received",
            to_address=patient.email,
            body="Hello",
            status="suppressed",
            last_error="Email updates are turned off for this account.",
        )
        client = client_for(admin_user)
        response = client.post(f"/api/v1/messaging/deliveries/{message.pk}/retry")
        assert response.status_code == 409
        assert response.data["error"]["code"] == "message_suppressed"
        message.refresh_from_db()
        assert message.status == "suppressed"
