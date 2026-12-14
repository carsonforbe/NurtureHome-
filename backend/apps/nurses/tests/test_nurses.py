from datetime import timedelta

import pytest
from django.utils import timezone
from rest_framework.test import APIClient

from apps.accounts.models import UserRole
from apps.accounts.tokens import issue_tokens
from apps.nurses.models import (
    CredentialKind,
    CredentialStatus,
    NurseAvailability,
    NurseCredential,
    NurseProfile,
)
from conftest import make_user

pytestmark = pytest.mark.django_db


def client_for(user):
    access, _refresh, _session = issue_tokens(user, None, amr=("pwd", "totp"))
    client = APIClient()
    client.credentials(HTTP_AUTHORIZATION=f"Bearer {access}")
    return client


@pytest.fixture
def nurse_client(nurse):
    return client_for(nurse)


@pytest.fixture
def verified_profile(nurse):
    profile = nurse.nurse_profile
    profile.registration_number = "NCK-12345"
    profile.verified_at = timezone.now()
    profile.is_accepting_visits = True
    profile.save()
    nurse.mfa_enabled = True
    nurse.save(update_fields=["mfa_enabled"])
    NurseCredential.objects.create(
        profile=profile,
        kind=CredentialKind.NURSING_LICENSE,
        title="Nursing council licence",
        reference_number="NCK-12345",
        status=CredentialStatus.VERIFIED,
        expires_on=timezone.localdate() + timedelta(days=365),
    )
    return profile


class TestNurseProfile:
    def test_profile_is_created_for_nurse_account(self, nurse):
        assert NurseProfile.objects.filter(user=nurse).exists()

    def test_patient_cannot_open_nurse_profile(self, authenticated):
        assert authenticated.get("/api/v1/nurses/profile").status_code == 403

    def test_nurse_updates_professional_details(self, nurse_client):
        response = nurse_client.patch(
            "/api/v1/nurses/profile",
            {
                "registration_number": "NCK-7788",
                "qualifications": "BSc Nursing",
                "specialities": "wound care, maternal health",
                "years_experience": 6,
                "is_accepting_visits": True,
                "verified": True,
            },
            format="json",
        )
        assert response.status_code == 200, response.data
        assert response.data["registration_number"] == "NCK-7788"
        assert response.data["specialities"] == "wound care, maternal health"
        assert response.data["verified"] is False
        assert response.data["is_assignable"] is False

    def test_assignability_requires_verification_and_current_licence(self, nurse, verified_profile):
        assert verified_profile.is_assignable is True
        verified_profile.credentials.update(expires_on=timezone.localdate() - timedelta(days=1))
        verified_profile.refresh_from_db()
        assert verified_profile.is_assignable is False
        assert "licence" in verified_profile.assignability_reason.lower()

    def test_missing_second_factor_blocks_assignment(self, nurse, verified_profile):
        nurse.mfa_enabled = False
        nurse.save(update_fields=["mfa_enabled"])
        assert verified_profile.is_assignable is False
        assert "second factor" in verified_profile.assignability_reason.lower()


class TestCredentials:
    def test_nurse_submits_credential_for_review(self, nurse_client):
        response = nurse_client.post(
            "/api/v1/nurses/credentials",
            {
                "kind": "nursing_license",
                "title": "Nursing council licence",
                "reference_number": "NCK-9911",
                "issuer": "Nursing Council of Kenya",
                "expires_on": (timezone.localdate() + timedelta(days=300)).isoformat(),
            },
            format="json",
        )
        assert response.status_code == 201, response.data
        assert response.data["status"] == "pending"
        assert response.data["status_label"] == "Pending review"

    def test_expiry_before_issue_is_rejected(self, nurse_client):
        response = nurse_client.post(
            "/api/v1/nurses/credentials",
            {
                "kind": "nursing_license",
                "title": "Licence",
                "reference_number": "X",
                "issued_on": "2026-01-01",
                "expires_on": "2025-01-01",
            },
            format="json",
        )
        assert response.status_code == 400

    def test_verified_credential_cannot_be_deleted(self, nurse_client, verified_profile):
        credential = verified_profile.credentials.first()
        response = nurse_client.delete(f"/api/v1/nurses/credentials/{credential.id}")
        assert response.status_code == 409
        assert response.data["error"]["code"] == "credential_locked"

    def test_patient_cannot_submit_credentials(self, authenticated):
        response = authenticated.post(
            "/api/v1/nurses/credentials",
            {"kind": "nursing_license", "title": "Fake", "reference_number": "1"},
            format="json",
        )
        assert response.status_code == 403


class TestAvailability:
    def test_nurse_replaces_weekly_availability(self, nurse_client):
        response = nurse_client.put(
            "/api/v1/nurses/availability",
            {
                "slots": [
                    {"weekday": 0, "start_time": "08:00", "end_time": "17:00"},
                    {"weekday": 2, "start_time": "09:00", "end_time": "13:00"},
                ]
            },
            format="json",
        )
        assert response.status_code == 200, response.data
        assert len(response.data) == 2
        assert NurseAvailability.objects.filter(profile__user__email="nurse@example.com").count() == 2

    def test_overlapping_windows_are_rejected(self, nurse_client):
        response = nurse_client.put(
            "/api/v1/nurses/availability",
            {
                "slots": [
                    {"weekday": 1, "start_time": "08:00", "end_time": "12:00"},
                    {"weekday": 1, "start_time": "11:00", "end_time": "15:00"},
                ]
            },
            format="json",
        )
        assert response.status_code == 400

    def test_sunday_and_reversed_windows_are_rejected(self, nurse_client):
        sunday = nurse_client.put(
            "/api/v1/nurses/availability",
            {"slots": [{"weekday": 6, "start_time": "08:00", "end_time": "12:00"}]},
            format="json",
        )
        assert sunday.status_code == 400
        reversed_window = nurse_client.put(
            "/api/v1/nurses/availability",
            {"slots": [{"weekday": 1, "start_time": "12:00", "end_time": "08:00"}]},
            format="json",
        )
        assert reversed_window.status_code == 400

    def test_time_off_is_added_and_removed(self, nurse_client):
        start = timezone.localdate() + timedelta(days=3)
        response = nurse_client.post(
            "/api/v1/nurses/time-off",
            {"start_date": start.isoformat(), "end_date": (start + timedelta(days=2)).isoformat(), "reason": "Training"},
            format="json",
        )
        assert response.status_code == 201, response.data
        leave_id = response.data["id"]
        assert nurse_client.delete(f"/api/v1/nurses/time-off/{leave_id}").status_code == 204

    def test_time_off_cannot_start_in_the_past(self, nurse_client):
        yesterday = timezone.localdate() - timedelta(days=1)
        response = nurse_client.post(
            "/api/v1/nurses/time-off",
            {"start_date": yesterday.isoformat(), "end_date": yesterday.isoformat()},
            format="json",
        )
        assert response.status_code == 400

    def test_schedule_returns_only_own_visits(self, nurse_client):
        response = nurse_client.get("/api/v1/nurses/schedule")
        assert response.status_code == 200
        assert response.data["visits"] == []
        assert response.data["profile"]["email"] == "nurse@example.com"
