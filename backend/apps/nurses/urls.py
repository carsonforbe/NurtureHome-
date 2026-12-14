from django.urls import path

from .views import (
    NurseAvailabilityView,
    NurseCredentialDetailView,
    NurseCredentialListView,
    NurseDocumentDetailView,
    NurseDocumentDownloadView,
    NurseDocumentListView,
    NurseProfileView,
    NurseScheduleView,
    NurseTimeOffDetailView,
    NurseTimeOffListView,
)

urlpatterns = [
    path("profile", NurseProfileView.as_view(), name="nurse-profile"),
    path("credentials", NurseCredentialListView.as_view(), name="nurse-credentials"),
    path(
        "credentials/<uuid:credential_id>",
        NurseCredentialDetailView.as_view(),
        name="nurse-credential-detail",
    ),
    path("documents", NurseDocumentListView.as_view(), name="nurse-documents"),
    path(
        "documents/<uuid:document_id>",
        NurseDocumentDetailView.as_view(),
        name="nurse-document-detail",
    ),
    path(
        "documents/<uuid:document_id>/download",
        NurseDocumentDownloadView.as_view(),
        name="nurse-document-download",
    ),
    path("availability", NurseAvailabilityView.as_view(), name="nurse-availability"),
    path("time-off", NurseTimeOffListView.as_view(), name="nurse-time-off"),
    path(
        "time-off/<uuid:time_off_id>",
        NurseTimeOffDetailView.as_view(),
        name="nurse-time-off-detail",
    ),
    path("schedule", NurseScheduleView.as_view(), name="nurse-schedule"),
]
