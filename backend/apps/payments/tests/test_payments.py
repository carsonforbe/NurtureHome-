import hashlib
import hmac
import json
from datetime import timedelta
from decimal import Decimal

import pytest
from django.utils import timezone
from rest_framework.test import APIClient

from apps.accounts.models import UserRole
from apps.accounts.tokens import issue_tokens
from apps.audit.models import AuditEvent
from apps.bookings.models import Appointment
from apps.catalogue.models import Service, ServiceArea, ServiceCategory
from apps.notifications.models import Notification
from apps.operations.models import Payment, PaymentMethod
from apps.patients.models import CareRecipient, ensure_patient_profile
from apps.payments import pesacore
from apps.payments.models import GatewayTransaction, PaymentEvent, TransactionStatus
from conftest import make_user

pytestmark = pytest.mark.django_db

BASE = "/api/v1/payments"
ADMIN_BASE = "/api/v1/operations/payments/transactions"
API_KEY = "pck_test_synthetic_key"
WEBHOOK_SECRET = "whsec_test_synthetic"
PAYMENT_ID = "b4239ca95a2e4e7f"


def client_for(user):
    access, _refresh, _session = issue_tokens(user, None, amr=("pwd", "totp"))
    client = APIClient()
    client.credentials(HTTP_AUTHORIZATION=f"Bearer {access}")
    return client


def future_date(days=3, weekday=0):
    value = timezone.localdate() + timedelta(days=days)
    while value.weekday() != weekday:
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
        reference="NHC-261214-PAY001",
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
def admin_user(db):
    return make_user("admin@example.com", role=UserRole.ADMIN, full_name="Admin Wanjiku")


@pytest.fixture
def patient_client(patient):
    return client_for(patient)


@pytest.fixture
def admin_client(admin_user):
    return client_for(admin_user)


def paid_payload(reference, *, status="paid", amount=None, currency="KES"):
    transaction = GatewayTransaction.objects.get(reference=reference)
    value = transaction.amount_kes if amount is None else Decimal(amount)
    return {
        "id": PAYMENT_ID,
        "status": status,
        "amount": int(value),
        "currency": currency,
        "receipt": "UJGANB314M",
        "reference": reference,
    }


@pytest.fixture
def stub_provider(settings, monkeypatch):
    """Replace the HTTPS calls with a deterministic fake."""
    settings.PESACORE_API_KEY = API_KEY
    settings.PESACORE_WEBHOOK_SECRET = WEBHOOK_SECRET
    settings.PESACORE_BASE_URL = "https://pay.pesacore.co.ke"
    calls = []

    def fake_request(method, path, payload=None, idempotency_key=""):
        calls.append((method, path, payload))
        if method == "POST" and path == "/api/v1/payments":
            return {
                "id": PAYMENT_ID,
                "status": "accepted",
                "amount": payload["amount"],
                "currency": "KES",
                "checkout_url": "https://pay.pesacore.co.ke/checkout/synthetic",
            }
        if method == "GET" and path == f"/api/v1/payments/{PAYMENT_ID}":
            reference = GatewayTransaction.objects.get(
                provider_payment_id=PAYMENT_ID
            ).reference
            return paid_payload(reference)
        raise AssertionError(f"Unexpected PesaCore request {method} {path}")

    monkeypatch.setattr(pesacore, "_request", fake_request)
    return calls


def signed(body: str, secret: str = WEBHOOK_SECRET) -> str:
    return hmac.new(secret.encode(), body.encode(), hashlib.sha256).hexdigest()


class TestInitialize:
    def test_starts_an_mpesa_prompt_for_own_appointment(
        self, patient_client, patient, appointment, stub_provider
    ):
        response = patient_client.post(
            f"{BASE}/initialize",
            {"appointment_reference": appointment.reference},
            format="json",
        )
        assert response.status_code == 201, response.data
        assert response.data["status"] == TransactionStatus.PENDING
        assert response.data["authorization_url"].startswith("https://pay.pesacore.co.ke/")
        assert response.data["amount_kes"] == "4700.00"
        assert response.data["payer_phone"] == "254722000111"
        assert response.data["appointment_reference"] == appointment.reference
        transaction = GatewayTransaction.objects.get()
        assert transaction.initiated_by == patient
        assert transaction.provider_payment_id == PAYMENT_ID
        assert AuditEvent.objects.filter(action="payment.initialized").exists()
        method, path, payload = stub_provider[0]
        assert payload["amount"] == 4700
        assert payload["currency"] == "KES"

    def test_reuses_a_recent_prompt(self, patient_client, appointment, stub_provider):
        first = patient_client.post(
            f"{BASE}/initialize", {"appointment_reference": appointment.reference}, format="json"
        )
        second = patient_client.post(
            f"{BASE}/initialize", {"appointment_reference": appointment.reference}, format="json"
        )
        assert first.data["reference"] == second.data["reference"]
        assert GatewayTransaction.objects.count() == 1

    def test_returns_503_when_gateway_is_off(self, patient_client, appointment, settings):
        settings.PESACORE_API_KEY = ""
        response = patient_client.post(
            f"{BASE}/initialize", {"appointment_reference": appointment.reference}, format="json"
        )
        assert response.status_code == 503
        assert response.data["error"]["code"] == "gateway_unconfigured"

    def test_appointment_without_a_phone_is_refused(
        self, patient_client, appointment, stub_provider
    ):
        appointment.contact_phone = ""
        appointment.owner.phone = ""
        appointment.owner.save()
        appointment.save()
        response = patient_client.post(
            f"{BASE}/initialize", {"appointment_reference": appointment.reference}, format="json"
        )
        assert response.status_code == 400
        assert response.data["error"]["code"] == "phone_required"

    def test_another_patients_appointment_is_hidden(self, appointment, stub_provider):
        other = make_user("other@example.com")
        response = client_for(other).post(
            f"{BASE}/initialize", {"appointment_reference": appointment.reference}, format="json"
        )
        assert response.status_code == 404

    def test_cancelled_appointment_cannot_be_paid(
        self, patient_client, appointment, stub_provider
    ):
        appointment.status = "cancelled_by_patient"
        appointment.save()
        response = patient_client.post(
            f"{BASE}/initialize", {"appointment_reference": appointment.reference}, format="json"
        )
        assert response.status_code == 409


class TestVerifyAndLedger:
    def test_verify_writes_one_paid_ledger_entry(
        self, patient_client, appointment, stub_provider
    ):
        created = patient_client.post(
            f"{BASE}/initialize", {"appointment_reference": appointment.reference}, format="json"
        )
        response = patient_client.post(f"{BASE}/{created.data['reference']}/verify")
        assert response.status_code == 200, response.data
        assert response.data["status"] == TransactionStatus.SUCCEEDED
        assert response.data["receipt"] == "UJGANB314M"
        payment = Payment.objects.get()
        assert payment.method == PaymentMethod.PESACORE
        assert payment.amount_kes == Decimal("4700.00")
        assert payment.receipt_number == "UJGANB314M"
        assert payment.gateway_transaction.reference == created.data["reference"]
        assert payment.appointment == appointment
        assert Notification.objects.filter(
            user=appointment.owner, kind="payment_update"
        ).exists()

    def test_verify_is_idempotent(self, patient_client, appointment, stub_provider):
        created = patient_client.post(
            f"{BASE}/initialize", {"appointment_reference": appointment.reference}, format="json"
        )
        patient_client.post(f"{BASE}/{created.data['reference']}/verify")
        patient_client.post(f"{BASE}/{created.data['reference']}/verify")
        assert Payment.objects.count() == 1

    def test_amount_mismatch_is_not_credited(
        self, patient_client, appointment, stub_provider, monkeypatch
    ):
        created = patient_client.post(
            f"{BASE}/initialize", {"appointment_reference": appointment.reference}, format="json"
        )
        reference = created.data["reference"]
        monkeypatch.setattr(
            pesacore,
            "_request",
            lambda *_args, **_kwargs: paid_payload(reference, amount="10.00"),
        )
        response = patient_client.post(f"{BASE}/{reference}/verify")
        assert response.status_code == 200
        assert response.data["status"] == TransactionStatus.FAILED
        assert Payment.objects.count() == 0
        assert AuditEvent.objects.filter(action="payment.amount_mismatch").exists()


class TestWebhook:
    def _checkout(self, patient_client, appointment, stub_provider):
        created = patient_client.post(
            f"{BASE}/initialize", {"appointment_reference": appointment.reference}, format="json"
        )
        return created.data["reference"]

    def test_bad_signature_is_refused(self, api, patient_client, appointment, stub_provider):
        reference = self._checkout(patient_client, appointment, stub_provider)
        body = json.dumps(paid_payload(reference))
        response = api.post(
            f"{BASE}/webhook/pesacore",
            data=body,
            content_type="application/json",
            HTTP_X_MK_SIGNATURE="not-a-signature",
        )
        assert response.status_code == 401
        assert GatewayTransaction.objects.get(reference=reference).status == TransactionStatus.PENDING
        assert PaymentEvent.objects.count() == 0

    def test_signed_payment_marks_paid_and_repeat_is_harmless(
        self, api, patient_client, appointment, stub_provider
    ):
        reference = self._checkout(patient_client, appointment, stub_provider)
        body = json.dumps(paid_payload(reference))
        headers = {"HTTP_X_MK_SIGNATURE": signed(body)}
        first = api.post(f"{BASE}/webhook/pesacore", data=body, content_type="application/json", **headers)
        second = api.post(f"{BASE}/webhook/pesacore", data=body, content_type="application/json", **headers)
        assert first.status_code == 200
        assert json.loads(first.content)["outcome"] == "processed"
        assert second.status_code == 200
        assert json.loads(second.content)["outcome"] == "processed"
        assert GatewayTransaction.objects.get(reference=reference).status == TransactionStatus.SUCCEEDED
        assert Payment.objects.count() == 1
        assert PaymentEvent.objects.count() == 1

    def test_failed_payment_is_recorded(self, api, patient_client, appointment, stub_provider):
        reference = self._checkout(patient_client, appointment, stub_provider)
        body = json.dumps(paid_payload(reference, status="failed"))
        response = api.post(
            f"{BASE}/webhook/pesacore",
            data=body,
            content_type="application/json",
            HTTP_X_MK_SIGNATURE=signed(body),
        )
        assert response.status_code == 200
        assert GatewayTransaction.objects.get(reference=reference).status == TransactionStatus.FAILED
        assert Payment.objects.count() == 0


class TestAdminReconciliation:
    def _paid_transaction(self, patient_client, appointment, stub_provider):
        created = patient_client.post(
            f"{BASE}/initialize", {"appointment_reference": appointment.reference}, format="json"
        )
        patient_client.post(f"{BASE}/{created.data['reference']}/verify")
        return GatewayTransaction.objects.get(reference=created.data["reference"])

    def test_patient_cannot_list_transactions(self, patient_client):
        assert patient_client.get(ADMIN_BASE).status_code == 403

    def test_admin_lists_transactions_with_count(
        self, admin_client, patient_client, appointment, stub_provider
    ):
        self._paid_transaction(patient_client, appointment, stub_provider)
        response = admin_client.get(ADMIN_BASE)
        assert response.status_code == 200
        assert response.data["count"] == 1
        assert response.data["results"][0]["status"] == TransactionStatus.SUCCEEDED

    def test_reconcile_recovers_a_pending_payment(
        self, admin_client, patient_client, appointment, stub_provider
    ):
        created = patient_client.post(
            f"{BASE}/initialize", {"appointment_reference": appointment.reference}, format="json"
        )
        transaction = GatewayTransaction.objects.get(reference=created.data["reference"])
        response = admin_client.post(f"{ADMIN_BASE}/{transaction.pk}/reconcile")
        assert response.status_code == 200, response.data
        assert response.data["status"] == TransactionStatus.SUCCEEDED
        transaction.refresh_from_db()
        assert transaction.status == TransactionStatus.SUCCEEDED
        assert Payment.objects.count() == 1

    def test_reconcile_all_checks_pending(self, admin_client, patient_client, appointment, stub_provider):
        patient_client.post(
            f"{BASE}/initialize", {"appointment_reference": appointment.reference}, format="json"
        )
        response = admin_client.post(f"{ADMIN_BASE}/reconcile")
        assert response.status_code == 200, response.data
        assert response.data["checked"] == 1
        assert response.data["changed"] == 1

    def test_admin_refund_records_transaction_and_ledger(
        self, admin_client, patient_client, appointment, stub_provider, monkeypatch
    ):
        transaction = self._paid_transaction(patient_client, appointment, stub_provider)

        def no_provider_call(*_args, **_kwargs):
            raise AssertionError("PesaCore has no refund API; no provider call is allowed")

        monkeypatch.setattr(pesacore, "_request", no_provider_call)
        response = admin_client.post(
            f"{ADMIN_BASE}/{transaction.pk}/refund",
            {"amount_kes": "700.00", "reason": "Visit was shorter than booked."},
            format="json",
        )
        assert response.status_code == 200, response.data
        assert response.data["transaction"]["status"] == TransactionStatus.PARTIALLY_REFUNDED
        assert response.data["refund"]["status"] == "processed"
        assert response.data["refund"]["provider_status"] == "manual"
        transaction.refresh_from_db()
        assert transaction.refunded_amount_kes == Decimal("700.00")
        payment = Payment.objects.get()
        payment.refresh_from_db()
        assert payment.refunded_amount_kes == Decimal("700.00")
        assert payment.status == "partially_refunded"
        assert AuditEvent.objects.filter(action="payment.refunded_manually").exists()

    def test_manual_refund_of_gateway_payment_is_refused(
        self, admin_client, patient_client, appointment, stub_provider
    ):
        transaction = self._paid_transaction(patient_client, appointment, stub_provider)
        payment = Payment.objects.get()
        response = admin_client.post(
            f"/api/v1/operations/payments/{payment.pk}/refund",
            {"amount_kes": "100.00", "reason": "Wrong amount taken."},
            format="json",
        )
        assert response.status_code == 409
        assert response.data["error"]["code"] == "gateway_refund_required"
        transaction.refresh_from_db()
        assert transaction.refunded_amount_kes == Decimal("0.00")


class TestPublishedContract:
    """Checks against the PesaCore API page: amount, phone, redirect and signature."""

    def _create(self, monkeypatch, **overrides):
        captured = {}

        def fake_request(method, path, payload=None, idempotency_key=""):
            captured["payload"] = payload
            return {"id": PAYMENT_ID, "status": "accepted"}

        monkeypatch.setattr(pesacore, "_request", fake_request)
        values = {
            "amount_kes": Decimal("4700"),
            "phone": "+254 722 000 111",
            "reference": "MPE-261214-ABC123",
            "redirect_url": "https://app.example.com/app/appointments?payment=return",
        }
        values.update(overrides)
        pesacore.create_payment(**values)
        return captured["payload"]

    def test_kes_is_sent_as_whole_shillings(self, settings, monkeypatch):
        settings.PESACORE_API_KEY = API_KEY
        payload = self._create(monkeypatch)
        assert payload["amount"] == 4700
        assert isinstance(payload["amount"], int)
        assert payload["currency"] == "KES"

    def test_fractional_shillings_are_refused(self, settings):
        settings.PESACORE_API_KEY = API_KEY
        with pytest.raises(pesacore.PesacoreError) as error:
            pesacore.create_payment(
                amount_kes=Decimal("10.50"),
                phone="0722000111",
                reference="MPE-261214-ABC123",
                redirect_url="",
            )
        assert error.value.code == "amount_invalid"

    def test_amount_outside_the_published_range_is_refused(self, settings):
        settings.PESACORE_API_KEY = API_KEY
        for amount in (Decimal("0"), Decimal("1000001")):
            with pytest.raises(pesacore.PesacoreError) as error:
                pesacore.create_payment(
                    amount_kes=amount,
                    phone="0722000111",
                    reference="MPE-261214-ABC123",
                    redirect_url="",
                )
            assert error.value.code == "amount_invalid"

    def test_kenyan_number_is_normalised_to_254(self, settings, monkeypatch):
        settings.PESACORE_API_KEY = API_KEY
        assert pesacore.normalise_phone("0722 000 111") == "254722000111"
        assert pesacore.normalise_phone("00254722000111") == "254722000111"
        assert pesacore.normalise_phone("+254 722 000 111") == "254722000111"
        assert pesacore.normalise_phone("0110 000 111") == "254110000111"
        assert pesacore.normalise_phone("020 123 4567") == ""
        payload = self._create(monkeypatch, phone="0722 000 111")
        assert payload["phone"] == "254722000111"

    def test_number_with_a_wrong_shape_is_not_sent(self, settings):
        settings.PESACORE_API_KEY = API_KEY
        with pytest.raises(pesacore.PesacoreError) as error:
            pesacore.create_payment(
                amount_kes=Decimal("100"),
                phone="020 123 4567",
                reference="MPE-261214-ABC123",
                redirect_url="",
            )
        assert error.value.code == "phone_invalid"

    def test_http_redirect_is_omitted(self, settings, monkeypatch):
        settings.PESACORE_API_KEY = API_KEY
        payload = self._create(monkeypatch, redirect_url="http://localhost:5173/app")
        assert "redirect_url" not in payload
        payload = self._create(monkeypatch)
        assert payload["redirect_url"].startswith("https://")

    def test_signature_accepts_an_optional_prefix(self, settings):
        settings.PESACORE_WEBHOOK_SECRET = WEBHOOK_SECRET
        body = b'{"id":"b4239ca95a2e4e7f","status":"paid","amount":4700,"currency":"KES"}'
        digest = signed(body.decode())
        assert pesacore.verify_signature(body, digest)
        assert pesacore.verify_signature(body, f"sha256={digest}")
        assert pesacore.verify_signature(body, digest.upper())
        assert not pesacore.verify_signature(body, digest[:-1] + "0")

    def test_settlement_error_is_explained(self, settings):
        settings.PESACORE_WEBHOOK_SECRET = ""
        assert pesacore.ERROR_MESSAGES["settlement_required"].startswith("M-Pesa is not open yet")
