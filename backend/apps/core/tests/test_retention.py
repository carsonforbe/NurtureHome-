from datetime import timedelta

import pytest
from django.core.management import call_command
from django.utils import timezone

from apps.accounts.models import EmailVerificationToken, PasswordResetToken, UserSession
from apps.audit.models import AuditEvent
from apps.messaging.models import OutboundMessage
from apps.notifications.models import Notification
from conftest import make_user

pytestmark = pytest.mark.django_db


def age(instance, days):
    model = type(instance)
    when = timezone.now() - timedelta(days=days)
    field = "queued_at" if model is OutboundMessage else "created_at"
    model.objects.filter(pk=instance.pk).update(**{field: when})


class TestRetention:
    def test_purges_only_expired_operational_records(self, patient, capsys):
        old_session = UserSession.objects.create(
            user=patient,
            jti="old-session",
            expires_at=timezone.now() - timedelta(days=200),
        )
        new_session = UserSession.objects.create(
            user=patient,
            jti="new-session",
            expires_at=timezone.now() + timedelta(days=1),
        )
        old_token = PasswordResetToken.objects.create(
            user=patient,
            token_hash="a" * 64,
            expires_at=timezone.now() + timedelta(hours=1),
        )
        new_token = EmailVerificationToken.objects.create(
            user=patient,
            token_hash="b" * 64,
            expires_at=timezone.now() + timedelta(hours=1),
        )
        old_notification = Notification.objects.create(
            user=patient, kind="payment_update", title="Old", body="Old", read_at=timezone.now()
        )
        new_notification = Notification.objects.create(
            user=patient, kind="payment_update", title="New", body="New", read_at=timezone.now()
        )
        old_message = OutboundMessage.objects.create(
            user=patient,
            channel="email",
            kind="booking_received",
            to_address=patient.email,
            body="Old",
            status="sent",
        )
        new_message = OutboundMessage.objects.create(
            user=patient,
            channel="email",
            kind="booking_received",
            to_address=patient.email,
            body="New",
            status="sent",
        )
        age(old_session, 400)
        age(old_token, 90)
        age(old_notification, 400)
        age(old_message, 400)

        call_command("purge_expired", "--dry-run")
        assert UserSession.objects.filter(pk=old_session.pk).exists()

        call_command("purge_expired")

        assert not UserSession.objects.filter(pk=old_session.pk).exists()
        assert UserSession.objects.filter(pk=new_session.pk).exists()
        assert not PasswordResetToken.objects.filter(pk=old_token.pk).exists()
        assert EmailVerificationToken.objects.filter(pk=new_token.pk).exists()
        assert not Notification.objects.filter(pk=old_notification.pk).exists()
        assert Notification.objects.filter(pk=new_notification.pk).exists()
        assert not OutboundMessage.objects.filter(pk=old_message.pk).exists()
        assert OutboundMessage.objects.filter(pk=new_message.pk).exists()
        assert AuditEvent.objects.filter(action="system.retention_purged").exists()

    def test_queued_messages_are_never_purged(self, patient):
        queued = OutboundMessage.objects.create(
            user=patient,
            channel="sms",
            kind="visit_reminder",
            to_address=patient.phone,
            body="Pending",
            status="queued",
        )
        age(queued, 400)
        call_command("purge_expired")
        assert OutboundMessage.objects.filter(pk=queued.pk).exists()
