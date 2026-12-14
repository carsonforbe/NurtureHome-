from django.contrib import admin
from django.http import JsonResponse
from django.urls import include, path
from drf_spectacular.views import SpectacularAPIView, SpectacularSwaggerView

from apps.core.views import HealthView


def root(_request):
    return JsonResponse(
        {"service": "Nurture Homecare API", "version": "1.0.0", "docs": "/api/docs/"}
    )


urlpatterns = [
    path("", root),
    path("admin/", admin.site.urls),
    path("api/v1/health", HealthView.as_view(), name="health"),
    path("api/v1/auth/", include("apps.accounts.urls")),
    path("api/v1/audit/", include("apps.audit.urls")),
    path("api/v1/catalogue/", include("apps.catalogue.urls")),
    path("api/v1/patients/", include("apps.patients.urls")),
    path("api/v1/bookings/", include("apps.bookings.urls")),
    path("api/v1/nurses/", include("apps.nurses.urls")),
    path("api/v1/nurse/", include("apps.visits.urls")),
    path("api/v1/operations/", include("apps.operations.urls")),
    path("api/v1/payments/", include("apps.payments.urls")),
    path("api/v1/notifications/", include("apps.notifications.urls")),
    path("api/v1/messaging/", include("apps.messaging.urls")),
    path("api/v1/privacy/", include("apps.privacy.urls")),
    path("api/schema", SpectacularAPIView.as_view(), name="schema"),
    path("api/docs/", SpectacularSwaggerView.as_view(url_name="schema"), name="docs"),
]
