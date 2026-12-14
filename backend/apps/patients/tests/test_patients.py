from datetime import timedelta

import pytest
from django.utils import timezone

from apps.patients.models import CareRecipient, ensure_patient_profile
from conftest import make_user

pytestmark = pytest.mark.django_db


class TestPatientProfile:
    def test_self_recipient_is_created_automatically(self, authenticated, patient):
        response = authenticated.get("/api/v1/patients/recipients")
        assert response.status_code == 200
        assert len(response.data) == 1
        assert response.data[0]["is_self"] is True
        assert response.data[0]["full_name"] == patient.full_name

    def test_profile_can_store_emergency_contact(self, authenticated):
        response = authenticated.patch(
            "/api/v1/patients/profile",
            {
                "date_of_birth": "1990-04-12",
                "emergency_contact_name": "Sister",
                "emergency_contact_phone": "0722 000 111",
            },
            format="json",
        )
        assert response.status_code == 200
        assert response.data["emergency_contact_phone"] == "+254722000111"

    def test_future_date_of_birth_is_rejected(self, authenticated):
        tomorrow = (timezone.localdate() + timedelta(days=1)).isoformat()
        response = authenticated.patch(
            "/api/v1/patients/profile", {"date_of_birth": tomorrow}, format="json"
        )
        assert response.status_code == 400


class TestCareRecipients:
    def test_family_member_requires_authorisation_and_consent(self, authenticated):
        base = {
            "full_name": "Grace Wambui",
            "relationship": "parent",
            "date_of_birth": "1958-02-02",
            "phone": "0733 111 222",
        }
        missing = authenticated.post(
            "/api/v1/patients/recipients", base, format="json"
        )
        assert missing.status_code == 400

        response = authenticated.post(
            "/api/v1/patients/recipients",
            {
                **base,
                "authorisation_note": "I am her daughter and arrange her care.",
                "consent_to_care": True,
            },
            format="json",
        )
        assert response.status_code == 201, response.data
        assert response.data["relationship_label"] == "Parent"
        assert response.data["authorisation_confirmed_at"] is not None
        assert response.data["is_self"] is False

    def test_self_relationship_cannot_be_added(self, authenticated):
        response = authenticated.post(
            "/api/v1/patients/recipients",
            {
                "full_name": "Me Again",
                "relationship": "self",
                "authorisation_note": "This is my own record.",
                "consent_to_care": True,
            },
            format="json",
        )
        assert response.status_code == 400

    def test_recipients_are_private_to_their_owner(self, authenticated):
        other = make_user("other@example.com")
        _, recipient = ensure_patient_profile(other)
        response = authenticated.get(f"/api/v1/patients/recipients/{recipient.id}")
        assert response.status_code == 404

    def test_self_recipient_cannot_be_deleted(self, authenticated):
        me = authenticated.get("/api/v1/patients/recipients").data[0]
        response = authenticated.delete(f"/api/v1/patients/recipients/{me['id']}")
        assert response.status_code == 400
        assert CareRecipient.objects.get(pk=me["id"]).is_self is True

    def test_nurses_cannot_use_patient_endpoints(self, api, nurse):
        nurse.mfa_enabled = True
        nurse.save(update_fields=["mfa_enabled"])
        from apps.accounts.tokens import issue_tokens

        access, _refresh, _session = issue_tokens(nurse, None, amr=("pwd", "totp"))
        api.credentials(HTTP_AUTHORIZATION=f"Bearer {access}")
        assert api.get("/api/v1/patients/recipients").status_code == 403
