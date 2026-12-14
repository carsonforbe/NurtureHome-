from rest_framework import generics

from apps.accounts.permissions import IsAdmin

from .models import AuditEvent
from .serializers import AuditEventSerializer


class AuditEventListView(generics.ListAPIView):
    """Read-only audit trail for administrators. Filters: action, actor_email."""

    serializer_class = AuditEventSerializer
    permission_classes = [IsAdmin]
    queryset = AuditEvent.objects.all().select_related("actor")

    def get_queryset(self):
        queryset = super().get_queryset()
        action = self.request.query_params.get("action")
        actor_email = self.request.query_params.get("actor_email")
        if action:
            queryset = queryset.filter(action=action)
        if actor_email:
            queryset = queryset.filter(actor_email__iexact=actor_email)
        return queryset
