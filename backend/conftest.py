"""Test fixtures. Synthetic data only."""
import pytest
import pyotp
from rest_framework.test import APIClient

from apps.accounts.models import User, UserRole


@pytest.fixture(autouse=True)
def clear_cache():
    from django.core.cache import cache

    cache.clear()
    yield
    cache.clear()


@pytest.fixture
def api() -> APIClient:
    return APIClient()


def make_user(email, password="StrongPass!2345", **kwargs) -> User:
    defaults = {
        "full_name": "Test Person",
        "phone": "+254712345678",
        "role": UserRole.PATIENT,
    }
    defaults.update(kwargs)
    return User.objects.create_user(email=email, password=password, **defaults)


@pytest.fixture
def patient(db) -> User:
    return make_user("patient@example.com")


@pytest.fixture
def nurse(db) -> User:
    return make_user("nurse@example.com", role=UserRole.NURSE, full_name="Nurse Amani")


@pytest.fixture
def admin_user(db) -> User:
    return make_user(
        "admin@example.com", role=UserRole.ADMIN, is_staff=True, full_name="Admin Wanjiku"
    )


@pytest.fixture
def authenticated(api, patient):
    response = api.post(
        "/api/v1/auth/login",
        {"email": patient.email, "password": "StrongPass!2345"},
        format="json",
    )
    assert response.status_code == 200, response.data
    api.credentials(HTTP_AUTHORIZATION=f"Bearer {response.data['access']}")
    return api


def current_code(secret: str) -> str:
    return pyotp.TOTP(secret).now()
