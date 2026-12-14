"""Milestone 1 authentication, MFA, session and RBAC tests."""
import re

import pyotp
import pytest
from django.core import mail
from django.core.exceptions import ValidationError
from django.urls import reverse

from apps.accounts.models import RecoveryCode, User, UserSession
from apps.audit.models import AuditAction, AuditEvent
from conftest import make_user

PASSWORD = "StrongPass!2345"
XHR = {"HTTP_X_REQUESTED_WITH": "XMLHttpRequest"}


def login(api, email, password=PASSWORD):
    return api.post("/api/v1/auth/login", {"email": email, "password": password}, format="json")


def enrol_mfa(api, email, password=PASSWORD):
    """Return (recovery_codes, secret) after completing the staff/patient setup flow."""
    response = login(api, email, password)
    assert response.status_code == 200, response.data
    assert response.data["setup_required"] is True, response.data
    setup_token = response.data["mfa_token"]

    setup = api.post(
        "/api/v1/auth/mfa/setup",
        {},
        format="json",
        HTTP_AUTHORIZATION=f"Bearer {setup_token}",
    )
    assert setup.status_code == 200, setup.data
    secret = setup.data["secret"]
    code = pyotp.TOTP(secret).now()
    activate = api.post(
        "/api/v1/auth/mfa/activate",
        {"mfa_token": setup_token, "code": code},
        format="json",
    )
    assert activate.status_code == 200, activate.data
    return activate.data["recovery_codes"], secret


@pytest.mark.django_db
class TestRegistration:
    def test_registers_patient_and_returns_tokens(self, api):
        response = api.post(
            "/api/v1/auth/register",
            {
                "email": "New.Patient@Example.com",
                "full_name": "  Wanjiku   Kamau ",
                "phone": "0712 345 678",
                "password": PASSWORD,
                "accepted_terms": True,
            },
            format="json",
        )
        assert response.status_code == 201, response.data
        assert response.data["user"]["email"] == "new.patient@example.com"
        assert response.data["user"]["phone"] == "+254712345678"
        assert response.data["user"]["role"] == "patient"
        assert response.cookies["mn_refresh"]["httponly"] is True
        user = User.objects.get(email="new.patient@example.com")
        assert user.check_password(PASSWORD)
        assert user.accepted_terms_at is not None
        assert AuditEvent.objects.filter(action=AuditAction.REGISTERED, actor=user).exists()

    def test_rejects_duplicate_email_case_insensitive(self, api, patient):
        response = api.post(
            "/api/v1/auth/register",
            {
                "email": "PATIENT@example.com",
                "full_name": "Another Person",
                "phone": "0722000111",
                "password": PASSWORD,
                "accepted_terms": True,
            },
            format="json",
        )
        assert response.status_code == 400
        assert response.data["error"]["code"] == "validation_error"

    def test_rejects_weak_password_and_missing_terms(self, api):
        response = api.post(
            "/api/v1/auth/register",
            {
                "email": "weak@example.com",
                "full_name": "Weak Password",
                "phone": "0722000222",
                "password": "password",
                "accepted_terms": False,
            },
            format="json",
        )
        assert response.status_code == 400
        details = response.data["error"]["details"]
        assert "password" in details
        assert "accepted_terms" in details

    def test_rejects_invalid_kenyan_phone(self, api):
        response = api.post(
            "/api/v1/auth/register",
            {
                "email": "phone@example.com",
                "full_name": "Phone Check",
                "phone": "+15551234567",
                "password": PASSWORD,
                "accepted_terms": True,
            },
            format="json",
        )
        assert response.status_code == 400
        assert "phone" in response.data["error"]["details"]


@pytest.mark.django_db
class TestLogin:
    def test_login_returns_access_and_secure_refresh_cookie(self, api, patient):
        response = login(api, "Patient@Example.com")
        assert response.status_code == 200, response.data
        assert response.data["access"]
        assert response.data["user"]["email"] == patient.email
        cookie = response.cookies["mn_refresh"]
        assert cookie["httponly"] is True
        assert cookie["samesite"] == "Strict"
        patient.refresh_from_db()
        assert patient.last_login is not None
        assert AuditEvent.objects.filter(action=AuditAction.LOGIN_SUCCEEDED, actor=patient).exists()

    def test_login_rejects_bad_password_and_audits(self, api, patient):
        response = login(api, patient.email, "WrongPass!2345")
        assert response.status_code == 400
        assert AuditEvent.objects.filter(action=AuditAction.LOGIN_FAILED).exists()

    def test_login_locks_after_five_failures(self, api, patient):
        for _ in range(5):
            login(api, patient.email, "WrongPass!2345")
        response = login(api, patient.email, PASSWORD)
        assert response.status_code == 429
        assert response.data["error"]["code"] == "account_locked"
        assert AuditEvent.objects.filter(action=AuditAction.LOCKED_OUT).exists()

    def test_disabled_account_cannot_authenticate(self, api, patient):
        patient.is_active = False
        patient.save(update_fields=["is_active"])
        response = login(api, patient.email)
        assert response.status_code == 400


@pytest.mark.django_db
class TestMFA:
    def test_nurse_must_enrol_before_any_access(self, api, nurse):
        response = login(api, nurse.email)
        assert response.status_code == 200
        assert response.data["setup_required"] is True
        assert "access" not in response.data
        setup_token = response.data["mfa_token"]
        me = api.get("/api/v1/auth/me", HTTP_AUTHORIZATION=f"Bearer {setup_token}")
        assert me.status_code == 401

    def test_totp_enrolment_and_subsequent_login(self, api, nurse):
        recovery_codes, secret = enrol_mfa(api, nurse.email)
        assert len(recovery_codes) == 8
        nurse.refresh_from_db()
        assert nurse.mfa_enabled is True
        assert RecoveryCode.objects.filter(user=nurse, used_at__isnull=True).count() == 8

        response = login(api, nurse.email)
        assert response.data["mfa_required"] is True
        assert response.data["setup_required"] is False
        verify = api.post(
            "/api/v1/auth/mfa/verify",
            {"mfa_token": response.data["mfa_token"], "code": pyotp.TOTP(secret).now()},
            format="json",
        )
        assert verify.status_code == 200, verify.data
        assert verify.data["access"]
        assert nurse.email == verify.data["user"]["email"]
        assert AuditEvent.objects.filter(action=AuditAction.MFA_VERIFIED).count() == 0
        assert AuditEvent.objects.filter(action=AuditAction.LOGIN_SUCCEEDED, actor=nurse).count() == 2

    def test_wrong_code_is_rejected(self, api, nurse):
        enrol_mfa(api, nurse.email)
        response = login(api, nurse.email)
        result = api.post(
            "/api/v1/auth/mfa/verify",
            {"mfa_token": response.data["mfa_token"], "code": "000000"},
            format="json",
        )
        assert result.status_code == 400
        assert result.data["error"]["code"] == "invalid_code"
        assert "access" not in result.data
        assert AuditEvent.objects.filter(action=AuditAction.MFA_FAILED).exists()

    def test_recovery_code_works_once(self, api, nurse):
        recovery_codes, _secret = enrol_mfa(api, nurse.email)
        recovery = recovery_codes[0]

        response = login(api, nurse.email)
        used = api.post(
            "/api/v1/auth/mfa/verify",
            {"mfa_token": response.data["mfa_token"], "code": recovery},
            format="json",
        )
        assert used.status_code == 200, used.data

        response = login(api, nurse.email)
        reused = api.post(
            "/api/v1/auth/mfa/verify",
            {"mfa_token": response.data["mfa_token"], "code": recovery},
            format="json",
        )
        assert reused.status_code == 400

    def test_patient_can_enable_mfa_from_session(self, api, patient):
        response = login(api, patient.email)
        api.credentials(HTTP_AUTHORIZATION=f"Bearer {response.data['access']}")
        setup = api.post("/api/v1/auth/mfa/setup", {}, format="json")
        assert setup.status_code == 200
        code = pyotp.TOTP(setup.data["secret"]).now()
        activate = api.post(
            "/api/v1/auth/mfa/activate",
            {"mfa_token": response.data["access"], "code": code},
            format="json",
        )
        assert activate.status_code == 200, activate.data
        patient.refresh_from_db()
        assert patient.mfa_enabled is True

    def test_staff_cannot_disable_mfa(self, api, nurse):
        _recovery_codes, secret = enrol_mfa(api, nurse.email)
        response = login(api, nurse.email)
        verify = api.post(
            "/api/v1/auth/mfa/verify",
            {"mfa_token": response.data["mfa_token"], "code": pyotp.TOTP(secret).now()},
            format="json",
        )
        assert verify.status_code == 200, verify.data
        api.credentials(HTTP_AUTHORIZATION=f"Bearer {verify.data['access']}")
        disable = api.post(
            "/api/v1/auth/mfa/disable",
            {"password": PASSWORD, "code": pyotp.TOTP(secret).now()},
            format="json",
        )
        assert disable.status_code == 403
        assert disable.data["error"]["code"] == "mfa_required_for_role"


@pytest.mark.django_db
class TestRefreshAndSessions:
    def test_refresh_requires_same_origin_header(self, api, patient):
        login(api, patient.email)
        response = api.post("/api/v1/auth/refresh")
        assert response.status_code == 400
        assert response.data["error"]["code"] == "csrf_header_required"

    def test_refresh_rotates_and_rejects_reuse(self, api, patient):
        login(api, patient.email)
        old_cookie = api.cookies["mn_refresh"].value
        response = api.post("/api/v1/auth/refresh", **XHR)
        assert response.status_code == 200, response.data
        assert response.data["access"]
        new_cookie = response.cookies["mn_refresh"].value
        assert new_cookie != old_cookie

        from rest_framework.test import APIClient

        replay = APIClient()
        replay.cookies["mn_refresh"] = old_cookie
        reused = replay.post("/api/v1/auth/refresh", **XHR)
        assert reused.status_code == 401
        assert reused.data["error"]["code"] == "session_expired"

    def test_logout_revokes_refresh_and_session(self, api, patient):
        login(api, patient.email)
        logout = api.post("/api/v1/auth/logout", **XHR)
        assert logout.status_code == 204
        assert UserSession.objects.filter(user=patient, revoked_at__isnull=True).count() == 0
        assert api.post("/api/v1/auth/refresh", **XHR).status_code == 401
        assert AuditEvent.objects.filter(action=AuditAction.LOGGED_OUT).exists()

    def test_logout_all_invalidates_existing_access_token(self, api, patient):
        login(api, patient.email)
        access = api.post("/api/v1/auth/refresh", **XHR).data["access"]
        api.credentials(HTTP_AUTHORIZATION=f"Bearer {access}")
        assert api.get("/api/v1/auth/me").status_code == 200
        assert api.post("/api/v1/auth/logout-all").status_code == 204
        assert api.get("/api/v1/auth/me").status_code == 401

    def test_list_and_revoke_other_session(self, api, patient):
        login(api, patient.email)
        second = login(api, patient.email)
        first_access = second.data["access"]
        api.credentials(HTTP_AUTHORIZATION=f"Bearer {first_access}")
        sessions = api.get("/api/v1/auth/sessions")
        assert sessions.status_code == 200
        assert len(sessions.data) == 2
        target = next(s for s in sessions.data if not s["current"])
        revoke = api.post(f"/api/v1/auth/sessions/{target['id']}/revoke")
        assert revoke.status_code == 204
        assert UserSession.objects.filter(user=patient, revoked_at__isnull=True).count() == 1


@pytest.mark.django_db
class TestAccountSecurity:
    def test_me_requires_authentication(self, api):
        assert api.get("/api/v1/auth/me").status_code == 401

    def test_update_profile_normalises_phone(self, authenticated):
        response = authenticated.patch(
            "/api/v1/auth/me", {"full_name": "New Name", "phone": "0722 000 111"}, format="json"
        )
        assert response.status_code == 200
        assert response.data["phone"] == "+254722000111"
        assert AuditEvent.objects.filter(action=AuditAction.PROFILE_UPDATED).exists()

    def test_password_change_revokes_sessions(self, api, patient):
        login(api, patient.email)
        access = api.post("/api/v1/auth/refresh", **XHR).data["access"]
        api.credentials(HTTP_AUTHORIZATION=f"Bearer {access}")
        response = api.post(
            "/api/v1/auth/password/change",
            {"current_password": PASSWORD, "new_password": "AnotherPass!9876"},
            format="json",
        )
        assert response.status_code == 204
        assert api.get("/api/v1/auth/me").status_code == 401
        patient.refresh_from_db()
        assert patient.check_password("AnotherPass!9876")
        assert login(api, patient.email, PASSWORD).status_code == 400

    def test_password_reset_flow(self, api, patient):
        response = api.post(
            "/api/v1/auth/password/reset/request", {"email": patient.email}, format="json"
        )
        assert response.status_code == 202
        assert len(mail.outbox) == 1
        token = re.search(r"token=([^\s]+)", mail.outbox[0].body).group(1)

        confirm = api.post(
            "/api/v1/auth/password/reset/confirm",
            {"token": token, "new_password": "ResetPass!5566"},
            format="json",
        )
        assert confirm.status_code == 204
        assert login(api, patient.email, "ResetPass!5566").status_code == 200
        assert AuditEvent.objects.filter(action=AuditAction.PASSWORD_RESET_COMPLETED).exists()

        again = api.post(
            "/api/v1/auth/password/reset/confirm",
            {"token": token, "new_password": "ResetPass!7788"},
            format="json",
        )
        assert again.status_code == 400

    def test_password_reset_does_not_reveal_accounts(self, api):
        response = api.post(
            "/api/v1/auth/password/reset/request", {"email": "nobody@example.com"}, format="json"
        )
        assert response.status_code == 202
        assert len(mail.outbox) == 0


@pytest.mark.django_db
class TestRBACAndAudit:
    def test_patient_cannot_read_audit_trail(self, authenticated):
        assert authenticated.get("/api/v1/audit/events").status_code == 403

    def test_admin_can_read_audit_trail(self, api, admin_user, patient):
        login(api, patient.email)
        response = login(api, admin_user.email)
        assert response.status_code == 200
        assert response.data["mfa_required"] is True

        from apps.accounts.models import User as UserModel

        admin = UserModel.objects.get(pk=admin_user.pk)
        admin.mfa_enabled = True
        admin.save(update_fields=["mfa_enabled"])
        # Direct API access still requires a valid JWT; use a real token instead.
        from apps.accounts.tokens import issue_tokens

        access, _refresh, _session = issue_tokens(admin, None, amr=("pwd", "totp"))
        api.credentials(HTTP_AUTHORIZATION=f"Bearer {access}")
        events = api.get("/api/v1/audit/events")
        assert events.status_code == 200
        assert events.data["count"] >= 1

    def test_audit_records_are_immutable(self, db):
        event = AuditEvent.objects.create(action="test.event", actor_email="x@example.com")
        event.action = "changed"
        with pytest.raises(ValidationError):
            event.save()
        with pytest.raises(ValidationError):
            AuditEvent.objects.filter(pk=event.pk).update(action="changed")
        with pytest.raises(ValidationError):
            event.delete()

    def test_health_endpoint_is_public(self, api):
        response = api.get("/api/v1/health")
        assert response.status_code == 200
        assert response.data["database"] == "ok"
