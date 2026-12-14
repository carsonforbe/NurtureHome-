"""Single place that writes audit records. Failures never expose secrets."""
import logging

from .models import AuditEvent

logger = logging.getLogger("apps.audit")


def record(
    *,
    action: str,
    request=None,
    actor=None,
    actor_email: str = "",
    metadata: dict | None = None,
    target_type: str = "",
    target_id: str = "",
) -> AuditEvent | None:
    user = actor
    if user is None and request is not None:
        candidate = getattr(request, "user", None)
        if candidate is not None and getattr(candidate, "is_authenticated", False):
            user = candidate

    try:
        return AuditEvent.objects.create(
            actor=user if getattr(user, "pk", None) else None,
            actor_email=(getattr(user, "email", None) or actor_email or "")[:254],
            actor_role=getattr(user, "role", "") or "",
            action=action,
            target_type=target_type[:64],
            target_id=str(target_id)[:64],
            request_id=(getattr(request, "request_id", "") if request else "")[:64],
            ip_address=getattr(request, "client_ip", None) if request else None,
            user_agent=(request.headers.get("User-Agent", "") if request else "")[:300],
            metadata=metadata or {},
        )
    except Exception:  # pragma: no cover - must not break the request
        logger.exception("Failed to write audit event %s", action)
        return None
