from django.urls import path

from .views import (
    MyDataExportView,
    MyDataRequestView,
    OperationsDataRequestAnswerView,
    OperationsDataRequestListView,
)

urlpatterns = [
    path("requests", MyDataRequestView.as_view(), name="privacy-requests"),
    path("export", MyDataExportView.as_view(), name="privacy-export"),
    path(
        "operations/requests",
        OperationsDataRequestListView.as_view(),
        name="privacy-operations-requests",
    ),
    path(
        "operations/requests/<uuid:request_id>/answer",
        OperationsDataRequestAnswerView.as_view(),
        name="privacy-operations-answer",
    ),
]
