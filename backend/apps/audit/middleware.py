from django.utils.deprecation import MiddlewareMixin


class AuditContextMiddleware(MiddlewareMixin):
    """Placeholder for future request-scoped audit context (actor resolution)."""

    def process_request(self, request):
        request.audit_context = {}
