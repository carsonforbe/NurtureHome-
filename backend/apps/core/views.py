from django.core.cache import cache
from django.db import connection
from rest_framework import status
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from .serializers import HealthSerializer


class HealthView(APIView):
    """Liveness and dependency checks for load balancers and monitoring."""

    serializer_class = HealthSerializer
    authentication_classes = []
    permission_classes = [AllowAny]

    def get(self, request):
        database = "ok"
        cache_status = "ok"
        try:
            with connection.cursor() as cursor:
                cursor.execute("SELECT 1")
                cursor.fetchone()
        except Exception:
            database = "error"
        try:
            cache.set("health:probe", "ok", timeout=10)
            if cache.get("health:probe") != "ok":
                cache_status = "error"
        except Exception:
            cache_status = "error"

        healthy = database == "ok" and cache_status == "ok"
        return Response(
            {"status": "ok" if healthy else "degraded", "database": database, "cache": cache_status},
            status=status.HTTP_200_OK if healthy else status.HTTP_503_SERVICE_UNAVAILABLE,
        )
