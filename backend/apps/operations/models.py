"""Administrative records: complaints and the payment ledger.

Staff enter cash, bank transfers and mobile money they have seen arrive. PesaCore M-Pesa
payments are written into the same ledger by ``apps.payments`` once the provider confirms them.
"""
from decimal import Decimal

from django.conf import settings
from django.db import models

from apps.core.models import UUIDModel


class ComplaintCategory(models.TextChoices):
    CLINICAL = "clinical", "Clinical care"
    SCHEDULING = "scheduling", "Scheduling or lateness"
    BILLING = "billing", "Billing or payment"
    CONDUCT = "conduct", "Staff conduct"
    OTHER = "other", "Other"


class ComplaintStatus(models.TextChoices):
    NEW = "new", "New"
    IN_REVIEW = "in_review", "In review"
    RESOLVED = "resolved", "Resolved"
    DISMISSED = "dismissed", "Dismissed"


class Complaint(UUIDModel):
    """A complaint or concern raised by an account holder, logged by an administrator."""

    reference = models.CharField(max_length=24, unique=True)
    raised_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="complaints",
    )
    raised_by_name = models.CharField(max_length=120)
    raised_by_email = models.EmailField(blank=True)
    raised_by_phone = models.CharField(max_length=20, blank=True)
    appointment = models.ForeignKey(
        "bookings.Appointment",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="complaints",
    )
    category = models.CharField(max_length=20, choices=ComplaintCategory.choices)
    subject = models.CharField(max_length=160)
    details = models.TextField(max_length=4000)
    status = models.CharField(
        max_length=16, choices=ComplaintStatus.choices, default=ComplaintStatus.NEW
    )
    assigned_to = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="complaints_assigned",
    )
    resolution_note = models.TextField(blank=True, max_length=2000)
    resolved_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["status", "created_at"]),
            models.Index(fields=["category", "created_at"]),
        ]

    def __str__(self) -> str:
        return f"{self.reference} · {self.subject}"

    @property
    def is_open(self) -> bool:
        return self.status in (ComplaintStatus.NEW, ComplaintStatus.IN_REVIEW)


class PaymentMethod(models.TextChoices):
    CASH = "cash", "Cash"
    BANK_TRANSFER = "bank_transfer", "Bank transfer"
    MPESA_MANUAL = "mpesa_manual", "M-Pesa (recorded by hand)"
    PESACORE = "pesacore", "M-Pesa (PesaCore)"


class PaymentStatus(models.TextChoices):
    RECORDED = "recorded", "Recorded"
    PARTIALLY_REFUNDED = "partially_refunded", "Partially refunded"
    REFUNDED = "refunded", "Refunded"


class Payment(UUIDModel):
    """Money received for an appointment. Entered by an administrator, never by a client."""

    reference = models.CharField(max_length=24, unique=True)
    appointment = models.ForeignKey(
        "bookings.Appointment", on_delete=models.PROTECT, related_name="payments"
    )
    gateway_transaction = models.OneToOneField(
        "payments.GatewayTransaction",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="ledger_entry",
    )
    amount_kes = models.DecimalField(max_digits=10, decimal_places=2)
    method = models.CharField(max_length=20, choices=PaymentMethod.choices)
    receipt_number = models.CharField(max_length=64, blank=True)
    received_on = models.DateField()
    status = models.CharField(
        max_length=20, choices=PaymentStatus.choices, default=PaymentStatus.RECORDED
    )
    refunded_amount_kes = models.DecimalField(
        max_digits=10, decimal_places=2, default=Decimal("0.00")
    )
    refund_reason = models.CharField(max_length=300, blank=True)
    refunded_at = models.DateTimeField(null=True, blank=True)
    recorded_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="payments_recorded",
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-received_on", "-created_at"]
        indexes = [
            models.Index(fields=["appointment", "status"]),
            models.Index(fields=["received_on", "status"]),
        ]

    def __str__(self) -> str:
        return f"{self.reference} · KES {self.amount_kes} · {self.get_method_display()}"

    @property
    def outstanding_kes(self) -> Decimal:
        return self.amount_kes - self.refunded_amount_kes
