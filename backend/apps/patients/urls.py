from django.urls import path

from .views import CareRecipientDetailView, CareRecipientListView, PatientProfileView

urlpatterns = [
    path("profile", PatientProfileView.as_view(), name="patient-profile"),
    path("recipients", CareRecipientListView.as_view(), name="care-recipient-list"),
    path(
        "recipients/<uuid:recipient_id>",
        CareRecipientDetailView.as_view(),
        name="care-recipient-detail",
    ),
]
