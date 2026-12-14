"""M-Pesa gateway records.

Transaction state is derived only from verified PesaCore data: an HMAC-checked webhook or a
status check read from the provider. Nothing here is trusted from the browser.
"""
from decimal import Decimal

from django.conf import settings
from django.db import models

from apps.core.models import UUIDModel

PROVIDER = "pesacore"


class TransactionStatus(models.TextChoices):
    INITIALIZED = "initialized", "Initialised"
    PENDING = "pending", "Awaiting payment"
    SUCCEEDED = "succeeded", "Paid"
    FAILED = "failed", "Failed"
    ABANDONED = "abandoned", "Abandoned"
    PARTIALLY_REFUNDED = "partially_refunded", "Partially refunded"
    REFUNDED = "refunded", "Refunded"


PAID_STATUSES = (
    TransactionStatus.SUCCEEDED,
    TransactionStatus.PARTIALLY_REFUNDED,
    TransactionStatus.REFUNDED,
)


class GatewayTransaction(UUIDModel):
    """One attempt to collect money for an appointment through PesaCore."""

    reference = models.CharField(max_length=48, unique=True)
    provider = models.CharField(max_length=20, default=PROVIDER)
    provider_payment_id = models.CharField(max_length=64, blank=True, db_index=True)
    appointment = models.ForeignKey(
        "bookings.Appointment", on_delete=models.PROTECT, related_name="gateway_transactions"
    )
    initiated_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="gateway_transactions",
    )
    email = models.EmailField(blank=True)
    payer_phone = models.CharField(max_length=20, blank=True)
    amount_kes = models.DecimalField(max_digits=10, decimal_places=2)
    currency = models.CharField(max_length=3, default="KES")
    status = models.CharField(
        max_length=24, choices=TransactionStatus.choices, default=TransactionStatus.INITIALIZED
    )
    authorization_url = models.URLField(max_length=500, blank=True)
    receipt = models.CharField(max_length=64, blank=True)
    channel = models.CharField(max_length=32, blank=True)
    gateway_response = models.CharField(max_length=300, blank=True)
    failure_reason = models.CharField(max_length=300, blank=True)
    refunded_amount_kes = models.DecimalField(
        max_digits=10, decimal_places=2, default=Decimal("0.00")
    )
    initiated_at = models.DateTimeField(auto_now_add=True)
    paid_at = models.DateTimeField(null=True, blank=True)
    verified_at = models.DateTimeField(null=True, blank=True)
    last_checked_at = models.DateTimeField(null=True, blank=True)
    raw_response = models.JSONField(default=dict, blank=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-initiated_at"]
        indexes = [
            models.Index(fields=["appointment", "status"]),
            models.Index(fields=["status", "initiated_at"]),
        ]

    def __str__(self) -> str:
        return f"{self.reference} · KES {self.amount_kes} · {self.status}"

    @property
    def is_paid(self) -> bool:
        return self.status in PAID_STATUSES

    @property
    def outstanding_kes(self) -> Decimal:
        return self.amount_kes - self.refunded_amount_kes


class PaymentEvent(UUIDModel):
    """Every accepted webhook, kept for idempotency and audit."""

    provider = models.CharField(max_length=20, default=PROVIDER)
    event_key = models.CharField(max_length=128, unique=True)
    event_type = models.CharField(max_length=60)
    reference = models.CharField(max_length=64, blank=True)
    signature_valid = models.BooleanField(default=False)
    outcome = models.CharField(max_length=20, default="processed")
    detail = models.CharField(max_length=300, blank=True)
    payload = models.JSONField(default=dict, blank=True)
    received_at = models.DateTimeField(auto_now_add=True)
    processed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-received_at"]

    def __str__(self) -> str:
        return f"{self.event_type} · {self.outcome}"


class RefundStatus(models.TextChoices):
    PENDING = "pending", "Pending"
    PROCESSED = "processed", "Recorded"
    FAILED = "failed", "Failed"


class RefundRequest(UUIDModel):
    """A refund recorded against one gateway payment.

    PesaCore has no refund API. Staff send the money back from the till or bank account and
    record it here, so the transaction, the ledger and the audit trail agree.
    """

    transaction = models.ForeignKey(
        GatewayTransaction, on_delete=models.CASCADE, related_name="refunds"
    )
    amount_kes = models.DecimalField(max_digits=10, decimal_places=2)
    reason = models.CharField(max_length=300)
    status = models.CharField(
        max_length=16, choices=RefundStatus.choices, default=RefundStatus.PENDING
    )
    provider_status = models.CharField(max_length=32, blank=True)
    provider_reference = models.CharField(max_length=64, blank=True)
    failure_reason = models.CharField(max_length=300, blank=True)
    requested_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="refunds_requested",
    )
    raw_response = models.JSONField(default=dict, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    processed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self) -> str:
        return f"Refund KES {self.amount_kes} on {self.transaction_id} · {self.status}"
