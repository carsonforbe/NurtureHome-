from django.urls import path

from .views import (
    NurseConsentView,
    NurseObservationView,
    NurseVisitDetailView,
    NurseVisitListView,
    NurseVisitStatusView,
    NurseVisitUpdateView,
)

urlpatterns = [
    path("visits", NurseVisitListView.as_view(), name="nurse-visit-list"),
    path("visits/<str:reference>", NurseVisitDetailView.as_view(), name="nurse-visit-detail"),
    path(
        "visits/<str:reference>/status",
        NurseVisitStatusView.as_view(),
        name="nurse-visit-status",
    ),
    path(
        "visits/<str:reference>/notes",
        NurseVisitUpdateView.as_view(),
        name="nurse-visit-notes",
    ),
    path(
        "visits/<str:reference>/observations",
        NurseObservationView.as_view(),
        name="nurse-visit-observations",
    ),
    path(
        "visits/<str:reference>/consent",
        NurseConsentView.as_view(),
        name="nurse-visit-consent",
    ),
]
