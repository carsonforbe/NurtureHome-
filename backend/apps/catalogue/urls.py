from django.urls import path

from .views import ServiceAreaListView, ServiceDetailView, ServiceListView

urlpatterns = [
    path("services", ServiceListView.as_view(), name="service-list"),
    path("services/<slug:slug>", ServiceDetailView.as_view(), name="service-detail"),
    path("service-areas", ServiceAreaListView.as_view(), name="service-area-list"),
]
