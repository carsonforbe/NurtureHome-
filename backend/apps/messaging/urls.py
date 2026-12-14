from django.urls import path

from .views import (
    DeliveryListView,
    DeliveryRetryView,
    MessageTemplateDetailView,
    MessageTemplateListView,
    ReminderRunView,
)

urlpatterns = [
    path("deliveries", DeliveryListView.as_view(), name="messaging-deliveries"),
    path(
        "deliveries/<uuid:message_id>/retry",
        DeliveryRetryView.as_view(),
        name="messaging-delivery-retry",
    ),
    path("reminders/run", ReminderRunView.as_view(), name="messaging-reminders-run"),
    path("templates", MessageTemplateListView.as_view(), name="messaging-templates"),
    path(
        "templates/<uuid:template_id>",
        MessageTemplateDetailView.as_view(),
        name="messaging-template-detail",
    ),
]
