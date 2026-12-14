"""Delete expired operational records under the retention policy.

Clinical records, bookings, payments and the audit trail are never touched. This command only
removes finished sessions, spent tokens, read notifications and finished messages.
"""
from datetime import timedelta

from django.conf import settings
from django.core.management.base import BaseCommand
from django.db.models import Q
from django.utils import timezone

from apps.accounts.models import EmailVerificationToken, PasswordResetToken, UserSession
from apps.audit.services import record as audit_record
from apps.messaging.models import DeliveryStatus, OutboundMessage
from apps.notifications.models import Notification


class Command(BaseCommand):
    help = "Delete expired sessions, tokens, read notifications and finished messages."

    def add_arguments(self, parser):
        parser.add_argument(
            "--dry-run",
            action="store_true",
            help="Report what would be deleted without deleting anything.",
        )

    def handle(self, *args, **options):
        now = timezone.now()
        session_cutoff = now - timedelta(days=settings.RETENTION_SESSION_DAYS)
        token_cutoff = now - timedelta(days=settings.RETENTION_TOKEN_DAYS)
        notification_cutoff = now - timedelta(days=settings.RETENTION_NOTIFICATION_DAYS)
        message_cutoff = now - timedelta(days=settings.RETENTION_MESSAGE_DAYS)

        targets = {
            "sessions": UserSession.objects.filter(
                Q(expires_at__lt=session_cutoff) | Q(revoked_at__lt=session_cutoff)
            ),
            "password_reset_tokens": PasswordResetToken.objects.filter(
                created_at__lt=token_cutoff
            ),
            "email_verification_tokens": EmailVerificationToken.objects.filter(
                created_at__lt=token_cutoff
            ),
            "read_notifications": Notification.objects.filter(
                read_at__isnull=False, created_at__lt=notification_cutoff
            ),
            "finished_messages": OutboundMessage.objects.filter(
                queued_at__lt=message_cutoff,
                status__in=[
                    DeliveryStatus.SENT,
                    DeliveryStatus.FAILED,
                    DeliveryStatus.SKIPPED,
                    DeliveryStatus.SUPPRESSED,
                ],
            ),
        }

        counts = {name: queryset.count() for name, queryset in targets.items()}
        if options["dry_run"]:
            self.stdout.write(f"Dry run: {counts}")
            return

        for queryset in targets.values():
            queryset.delete()
        audit_record(
            action="system.retention_purged",
            metadata={"deleted": counts, "policy_days": {
                "sessions": settings.RETENTION_SESSION_DAYS,
                "tokens": settings.RETENTION_TOKEN_DAYS,
                "notifications": settings.RETENTION_NOTIFICATION_DAYS,
                "messages": settings.RETENTION_MESSAGE_DAYS,
            }},
        )
        self.stdout.write(self.style.SUCCESS(f"Retention purge finished: {counts}"))
