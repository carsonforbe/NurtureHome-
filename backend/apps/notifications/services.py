"""Notification helpers. Sending a notification never blocks the main action."""
import logging

from django.utils import timezone

from .models import Notification

logger = logging.getLogger("apps.notifications")

MAX_PER_USER = 200


def notify(*, user, kind: str, title: str, body: str, link: str = "") -> Notification | None:
    """Create an in-app notification. Returns None when the account is missing."""
    if user is None:
        return None
    try:
        notification = Notification.objects.create(
            user=user,
            kind=kind,
            title=title[:140],
            body=body[:500],
            link=link[:200],
        )
    except Exception:  # pragma: no cover - defensive, never break the caller
        logger.exception("Could not create notification for user %s", getattr(user, "pk", None))
        return None
    _trim(user)
    return notification


def _trim(user) -> None:
    """Keep the newest MAX_PER_USER rows per account so the table stays small."""
    keep = list(
        Notification.objects.filter(user=user)
        .order_by("-created_at")
        .values_list("pk", flat=True)[:MAX_PER_USER]
    )
    if len(keep) < MAX_PER_USER:
        return
    Notification.objects.filter(user=user).exclude(pk__in=keep).delete()


def unread_count(user) -> int:
    return Notification.objects.filter(user=user, read_at__isnull=True).count()


def mark_all_read(user) -> int:
    return Notification.objects.filter(user=user, read_at__isnull=True).update(
        read_at=timezone.now()
    )
