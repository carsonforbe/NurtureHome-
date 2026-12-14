from django.urls import path

from .views import (
    AppointmentDetailView,
    AppointmentListCreateView,
    AvailabilityView,
    CancelAppointmentView,
)

urlpatterns = [
    path("availability", AvailabilityView.as_view(), name="booking-availability"),
    path("", AppointmentListCreateView.as_view(), name="appointment-list"),
    path("<str:reference>", AppointmentDetailView.as_view(), name="appointment-detail"),
    path("<str:reference>/cancel", CancelAppointmentView.as_view(), name="appointment-cancel"),
]
