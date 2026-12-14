import pytest
from rest_framework.test import APIClient

from apps.accounts.tokens import issue_tokens
from apps.notifications.models import Notification, NotificationKind
from apps.notifications.services import notify
from conftest import make_user

pytestmark = pytest.mark.django_db

BASE = "/api/v1/notifications/"


def client_for(user):
    access, _refresh, _session = issue_tokens(user, None, amr=("pwd", "totp"))
    client = APIClient()
    client.credentials(HTTP_AUTHORIZATION=f"Bearer {access}")
    return client


@pytest.fixture
def patient_client(patient):
    return client_for(patient)


def make_note(user, title="Visit requested"):
    return notify(
        user=user,
        kind=NotificationKind.APPOINTMENT_REQUESTED,
        title=title,
        body="Your request was received.",
        link="/app/appointments",
    )


class TestNotificationList:
    def test_lists_own_notifications_with_unread_total(self, patient_client, patient):
        make_note(patient)
        make_note(patient, title="Visit confirmed")
        response = patient_client.get(BASE)
        assert response.status_code == 200
        assert response.data["unread"] == 2
        assert len(response.data["results"]) == 2
        assert response.data["results"][0]["title"] == "Visit confirmed"

    def test_other_people_notifications_are_hidden(self, patient_client, patient):
        stranger = make_user("stranger@example.com")
        make_note(stranger)
        response = patient_client.get(BASE)
        assert response.data["unread"] == 0
        assert response.data["results"] == []

    def test_unread_filter(self, patient_client, patient):
        first = make_note(patient)
        make_note(patient, title="Second")
        first.mark_read()
        response = patient_client.get(f"{BASE}?unread=true")
        assert len(response.data["results"]) == 1

    def test_unread_count_endpoint(self, patient_client, patient):
        make_note(patient)
        response = patient_client.get(f"{BASE}unread-count")
        assert response.data["unread"] == 1


class TestReadState:
    def test_mark_one_read(self, patient_client, patient):
        note = make_note(patient)
        response = patient_client.post(f"{BASE}{note.pk}/read")
        assert response.status_code == 200
        assert response.data["is_read"] is True
        note.refresh_from_db()
        assert note.read_at is not None

    def test_cannot_mark_another_users_note(self, patient_client, patient):
        stranger = make_user("other@example.com")
        note = make_note(stranger)
        response = patient_client.post(f"{BASE}{note.pk}/read")
        assert response.status_code == 404

    def test_mark_all_read(self, patient_client, patient):
        make_note(patient)
        make_note(patient, title="Second")
        response = patient_client.post(f"{BASE}read-all")
        assert response.status_code == 200
        assert response.data["unread"] == 0
        assert Notification.objects.filter(user=patient, read_at__isnull=True).count() == 0

    def test_requires_authentication(self, api):
        assert api.get(BASE).status_code == 401
