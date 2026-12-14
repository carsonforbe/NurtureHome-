from django.urls import path

from .views import (
    NotificationListView,
    NotificationPreferenceView,
    NotificationReadAllView,
    NotificationReadView,
    NotificationUnreadCountView,
)

urlpatterns = [
    path("", NotificationListView.as_view(), name="notifications-list"),
    path("unread-count", NotificationUnreadCountView.as_view(), name="notifications-unread"),
    path("read-all", NotificationReadAllView.as_view(), name="notifications-read-all"),
    path(
        "preferences",
        NotificationPreferenceView.as_view(),
        name="notifications-preferences",
    ),
    path("<uuid:notification_id>/read", NotificationReadView.as_view(), name="notifications-read"),
]
