"""Payment state changes for M-Pesa collection.

Rules:
* A transaction changes only from a PesaCore payload that passed an HMAC check or an
  authenticated status call.
* The amount and currency in that payload must match what we asked for.
* Webhooks are idempotent; a repeated event changes nothing.
* A paid transaction writes one ledger entry in ``apps.operations`` so reports and
  receipts agree with the provider.
"""
import hashlib
import logging
import secrets
from datetime import timedelta
from decimal import Decimal, InvalidOperation

from django.conf import settings
from django.db import transaction as db_transaction
from django.utils import timezone

from apps.audit.services import record as audit_record
from apps.core.api_errors import BusinessError, ConflictError

from . import pesacore
from .models import (
    GatewayTransaction,
    PaymentEvent,
    RefundRequest,
    RefundStatus,
    TransactionStatus,
)

logger = logging.getLogger("apps.payments")

PAYABLE_APPOINTMENT_STATUSES = ("requested", "confirmed")
REUSE_WINDOW_MINUTES = 30


# --------------------------------------------------------------------------- helpers


def _new_reference() -> str:
    stamp = timezone.localdate().strftime("%y%m%d")
    for _attempt in range(20):
        candidate = f"MPE-{stamp}-{secrets.token_hex(3).upper()}"
        if not GatewayTransaction.objects.filter(reference=candidate).exists():
            return candidate
    raise BusinessError("Could not create a payment reference. Try again.", code="reference_failed")


def redirect_url() -> str:
    """Where PesaCore sends the payer after the prompt."""
    configured = getattr(settings, "PESACORE_REDIRECT_URL", "")
    if configured:
        return configured
    return f"{settings.FRONTEND_URL.rstrip('/')}/app/appointments?payment=return"


def _paid_amount(appointment) -> Decimal:
    from django.db.models import F, Sum

    from apps.operations.models import Payment

    total = Payment.objects.filter(appointment=appointment).aggregate(
        value=Sum(F("amount_kes") - F("refunded_amount_kes"))
    )["value"]
    return total or Decimal("0.00")


def _provider_amount(payload: dict) -> Decimal | None:
    """PesaCore sends KES in whole shillings, not in cents."""
    try:
        return Decimal(str(payload.get("amount"))).quantize(Decimal("0.01"))
    except (InvalidOperation, TypeError, ValueError):
        return None


def _provider_status(payload: dict) -> str:
    return str(payload.get("status") or "").lower()


def _event_key(payment_id: str, status: str) -> str:
    identity = f"{payment_id}|{status}"
    return hashlib.sha256(identity.encode("utf-8")).hexdigest()


# --------------------------------------------------------------------------- start a payment


def initialize_for_appointment(*, appointment, user, request=None) -> GatewayTransaction:
    """Create a PesaCore M-Pesa prompt for the unpaid balance of an appointment."""
    if not pesacore.configured():
        raise BusinessError(
            "M-Pesa payment is not switched on yet. Please pay the office directly.",
            code="gateway_unconfigured",
            status_code=503,
        )
    if appointment.status not in PAYABLE_APPOINTMENT_STATUSES:
        raise ConflictError(
            "This appointment cannot be paid now.", code="appointment_not_payable"
        )
    due = appointment.total_kes - _paid_amount(appointment)
    if due <= 0:
        raise ConflictError("This appointment is already paid in full.", code="already_paid")
    if due != due.to_integral_value():
        raise BusinessError(
            "M-Pesa payments must be whole shillings. Call the office to pay this amount.",
            code="amount_not_whole_shillings",
        )
    phone = pesacore.normalise_phone(appointment.contact_phone or getattr(user, "phone", "") or "")
    if len(phone) != 12 or not phone.startswith("254"):
        raise BusinessError(
            "Add a valid M-Pesa mobile number to this booking first.",
            code="phone_required",
        )

    recent = (
        GatewayTransaction.objects.filter(
            appointment=appointment,
            status__in=[TransactionStatus.INITIALIZED, TransactionStatus.PENDING],
            amount_kes=due,
            initiated_at__gte=timezone.now() - timedelta(minutes=REUSE_WINDOW_MINUTES),
        )
        .exclude(authorization_url="")
        .first()
    )
    if recent is not None:
        return recent

    reference = _new_reference()
    gateway = GatewayTransaction.objects.create(
        reference=reference,
        appointment=appointment,
        initiated_by=user,
        email=user.email,
        payer_phone=phone,
        amount_kes=due,
    )
    try:
        data = pesacore.create_payment(
            amount_kes=due,
            phone=phone,
            reference=reference,
            redirect_url=redirect_url(),
        )
    except pesacore.PesacoreError as exc:
        gateway.status = TransactionStatus.FAILED
        gateway.failure_reason = str(exc)[:300]
        gateway.save(update_fields=["status", "failure_reason", "updated_at"])
        audit_record(
            action="payment.initialize_failed",
            request=request,
            actor=user,
            target_type="gateway_transaction",
            target_id=gateway.reference,
            metadata={"code": exc.code, "message": str(exc)[:200]},
        )
        raise BusinessError(str(exc), code=exc.code, status_code=503) from exc

    gateway.provider_payment_id = str(data.get("id") or "")[:64]
    gateway.authorization_url = str(data.get("checkout_url") or "")[:500]
    gateway.status = TransactionStatus.PENDING
    gateway.gateway_response = str(data.get("status") or "")[:300]
    gateway.raw_response = data
    gateway.last_checked_at = timezone.now()
    gateway.save(
        update_fields=[
            "provider_payment_id",
            "authorization_url",
            "status",
            "gateway_response",
            "raw_response",
            "last_checked_at",
            "updated_at",
        ]
    )
    audit_record(
        action="payment.initialized",
        request=request,
        actor=user,
        target_type="gateway_transaction",
        target_id=gateway.reference,
        metadata={
            "appointment": appointment.reference,
            "amount_kes": str(gateway.amount_kes),
            "provider_payment_id": gateway.provider_payment_id,
        },
    )
    return gateway


# --------------------------------------------------------------------------- apply state


def apply_provider_state(
    transaction: GatewayTransaction, payload: dict, *, source: str, actor=None, request=None
) -> GatewayTransaction:
    """Apply a verified PesaCore payload. The only writer of paid state."""
    provider_status = _provider_status(payload)
    with db_transaction.atomic():
        current = GatewayTransaction.objects.select_for_update().get(pk=transaction.pk)
        previous = current.status
        current.gateway_response = str(
            payload.get("message") or payload.get("status") or ""
        )[:300]
        current.channel = "mpesa"
        current.last_checked_at = timezone.now()
        current.verified_at = timezone.now()
        current.raw_response = payload
        if payload.get("receipt"):
            current.receipt = str(payload["receipt"])[:64]
        provider_id = str(payload.get("id") or "")
        if provider_id and not current.provider_payment_id:
            current.provider_payment_id = provider_id[:64]

        mismatch = False
        if provider_status == "paid":
            amount = _provider_amount(payload)
            currency = str(payload.get("currency") or "KES").upper()
            if amount != current.amount_kes or currency != "KES":
                mismatch = True
                current.status = TransactionStatus.FAILED
                current.failure_reason = (
                    "The provider amount or currency did not match this payment."
                )
            elif current.status in (
                TransactionStatus.PARTIALLY_REFUNDED,
                TransactionStatus.REFUNDED,
            ):
                pass
            else:
                current.status = TransactionStatus.SUCCEEDED
                current.paid_at = current.paid_at or timezone.now()
                current.failure_reason = ""
        elif provider_status == "failed":
            if not current.is_paid:
                current.status = TransactionStatus.FAILED
                current.failure_reason = str(
                    payload.get("message") or "The payment was not completed."
                )[:300]
        elif not current.is_paid:
            current.status = TransactionStatus.PENDING

        current.save(
            update_fields=[
                "status",
                "gateway_response",
                "channel",
                "receipt",
                "provider_payment_id",
                "failure_reason",
                "paid_at",
                "verified_at",
                "last_checked_at",
                "raw_response",
                "updated_at",
            ]
        )

    if mismatch:
        audit_record(
            action="payment.amount_mismatch",
            request=request,
            actor=actor,
            target_type="gateway_transaction",
            target_id=current.reference,
            metadata={"source": source, "payload_amount": payload.get("amount")},
        )
        return current

    if current.status == TransactionStatus.SUCCEEDED and previous != TransactionStatus.SUCCEEDED:
        ledger = _write_ledger_entry(current)
        _notify_paid(current)
        audit_record(
            action="payment.succeeded",
            request=request,
            actor=actor,
            target_type="gateway_transaction",
            target_id=current.reference,
            metadata={
                "source": source,
                "amount_kes": str(current.amount_kes),
                "ledger": ledger.reference,
                "receipt": current.receipt,
            },
        )
    elif current.status != previous:
        audit_record(
            action="payment.gateway_status_changed",
            request=request,
            actor=actor,
            target_type="gateway_transaction",
            target_id=current.reference,
            metadata={"source": source, "from": previous, "to": current.status},
        )
    return current


def _write_ledger_entry(transaction: GatewayTransaction):
    from apps.operations.models import Payment, PaymentMethod
    from apps.operations.services import next_reference

    paid_on = timezone.localtime(transaction.paid_at or timezone.now()).date()
    ledger, _created = Payment.objects.get_or_create(
        gateway_transaction=transaction,
        defaults={
            "reference": next_reference("PAY", Payment),
            "appointment_id": transaction.appointment_id,
            "amount_kes": transaction.amount_kes,
            "method": PaymentMethod.PESACORE,
            "receipt_number": (transaction.receipt or transaction.provider_payment_id or transaction.reference)[
                :64
            ],
            "received_on": paid_on,
        },
    )
    return ledger


def _notify_paid(transaction: GatewayTransaction) -> None:
    from apps.notifications.models import NotificationKind
    from apps.notifications.services import notify

    appointment = transaction.appointment
    notify(
        user=appointment.owner,
        kind=NotificationKind.PAYMENT_UPDATE,
        title="Payment received",
        body=(
            f"We received KES {transaction.amount_kes:,.2f} for visit "
            f"{appointment.reference}. A receipt is in your payments list."
        ),
        link="/app/payments",
    )


# --------------------------------------------------------------------------- verify


def verify_transaction(*, transaction: GatewayTransaction, actor=None, request=None):
    if not transaction.provider_payment_id:
        raise BusinessError(
            "This checkout has no provider reference yet. Start the payment again.",
            code="provider_reference_missing",
            status_code=409,
        )
    try:
        data = pesacore.payment_status(transaction.provider_payment_id)
    except pesacore.PesacoreError as exc:
        raise BusinessError(str(exc), code=exc.code, status_code=502) from exc
    if str(data.get("id") or "") != transaction.provider_payment_id:
        raise BusinessError(
            "The provider reply did not match this payment reference.",
            code="reference_mismatch",
            status_code=409,
        )
    if str(data.get("reference") or transaction.reference) != transaction.reference:
        raise BusinessError(
            "The provider reply did not match this payment reference.",
            code="reference_mismatch",
            status_code=409,
        )
    return apply_provider_state(transaction, data, source="verify", actor=actor, request=request)


def reconcile_transaction(*, transaction: GatewayTransaction, actor, request=None):
    """Re-check one transaction against PesaCore and correct our records."""
    return verify_transaction(transaction=transaction, actor=actor, request=request)


# --------------------------------------------------------------------------- refunds


def refund_transaction(
    *, transaction: GatewayTransaction, amount: Decimal, reason: str, actor, request=None
) -> RefundRequest:
    """Record a refund that staff send back from the till or bank account.

    PesaCore has no refund endpoint. Nothing here touches the provider, so the money must be
    returned by hand first. The transaction, ledger and audit trail are written together.
    """
    with db_transaction.atomic():
        current = GatewayTransaction.objects.select_for_update().get(pk=transaction.pk)
        if current.status not in (
            TransactionStatus.SUCCEEDED,
            TransactionStatus.PARTIALLY_REFUNDED,
        ):
            raise ConflictError(
                "Only a paid transaction can be refunded.", code="transaction_not_paid"
            )
        remaining = current.amount_kes - current.refunded_amount_kes
        if amount <= 0 or amount > remaining:
            raise BusinessError(
                f"Refund between KES 1 and KES {remaining:.2f}.", code="invalid_refund_amount"
            )

        refund = RefundRequest.objects.create(
            transaction=current,
            amount_kes=amount,
            reason=reason,
            requested_by=actor,
            status=RefundStatus.PROCESSED,
            provider_status="manual",
            processed_at=timezone.now(),
        )
        current.refunded_amount_kes += amount
        current.status = (
            TransactionStatus.REFUNDED
            if current.refunded_amount_kes >= current.amount_kes
            else TransactionStatus.PARTIALLY_REFUNDED
        )
        current.save(update_fields=["refunded_amount_kes", "status", "updated_at"])
        ledger = getattr(current, "ledger_entry", None)

    if ledger is not None:
        from apps.operations.services import refund_payment

        refund_payment(
            payment=ledger,
            amount=amount,
            reason=reason,
            actor=actor,
            request=request,
            via_provider=True,
        )

    from apps.notifications.models import NotificationKind
    from apps.notifications.services import notify

    notify(
        user=current.appointment.owner,
        kind=NotificationKind.PAYMENT_UPDATE,
        title="Refund recorded",
        body=(
            f"We sent a refund of KES {amount:,.2f} for visit "
            f"{current.appointment.reference}. It can take a few days to reach you."
        ),
        link="/app/payments",
    )
    audit_record(
        action="payment.refunded_manually",
        request=request,
        actor=actor,
        target_type="gateway_transaction",
        target_id=current.reference,
        metadata={"amount_kes": str(amount), "reason": reason, "status": current.status},
    )
    return refund


# --------------------------------------------------------------------------- webhooks


def handle_webhook(
    *, raw_body: bytes, signature: str, payload: dict
) -> tuple[PaymentEvent | None, bool]:
    """Return (event, accepted). A bad signature is refused, not stored."""
    if not pesacore.verify_signature(raw_body, signature):
        return None, False

    data = payload.get("data") if isinstance(payload.get("data"), dict) else payload
    provider_id = str(data.get("id") or "")[:64]
    status_value = _provider_status(data)
    reference = str(data.get("reference") or "")[:64]
    event_type = f"payment.{status_value or 'unknown'}"[:60]
    key = _event_key(provider_id, status_value)

    event, created = PaymentEvent.objects.get_or_create(
        event_key=key,
        defaults={
            "event_type": event_type,
            "reference": reference,
            "signature_valid": True,
            "payload": payload,
        },
    )
    if not created:
        return event, True

    current = None
    if provider_id:
        current = GatewayTransaction.objects.filter(provider_payment_id=provider_id).first()
    if current is None and reference:
        current = GatewayTransaction.objects.filter(reference=reference).first()
        if current is not None and provider_id and current.provider_payment_id:
            current = None
    if current is None:
        event.outcome = "ignored"
        event.detail = "No matching transaction."
    elif status_value in ("paid", "failed"):
        apply_provider_state(current, data, source="webhook")
        event.outcome = "processed"
    else:
        event.outcome = "ignored"
        event.detail = f"Status {status_value or 'unknown'} needs no action."
    event.processed_at = timezone.now()
    event.save(
        update_fields=["outcome", "detail", "processed_at", "signature_valid", "reference"]
    )
    return event, True
