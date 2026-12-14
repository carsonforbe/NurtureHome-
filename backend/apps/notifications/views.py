from django.shortcuts import get_object_or_404
from rest_framework.response import Response
from rest_framework.views import APIView

from .models import Notification, NotificationPreference
from .serializers import NotificationPreferenceSerializer, NotificationSerializer
from .services import mark_all_read, unread_count

MAX_ITEMS = 50


class NotificationListView(APIView):
    """The newest notifications for the signed-in account, with an unread total."""

    serializer_class = NotificationSerializer

    def get(self, request):
        queryset = Notification.objects.filter(user=request.user)
        if request.query_params.get("unread") == "true":
            queryset = queryset.filter(read_at__isnull=True)
        results = list(queryset[:MAX_ITEMS])
        return Response(
            {
                "unread": unread_count(request.user),
                "results": NotificationSerializer(results, many=True).data,
                "limit": MAX_ITEMS,
            }
        )


class NotificationUnreadCountView(APIView):
    serializer_class = NotificationSerializer

    def get(self, request):
        return Response({"unread": unread_count(request.user)})


class NotificationReadView(APIView):
    serializer_class = NotificationSerializer

    def post(self, request, notification_id):
        notification = get_object_or_404(
            Notification, pk=notification_id, user=request.user
        )
        notification.mark_read()
        return Response(NotificationSerializer(notification).data)


class NotificationReadAllView(APIView):
    serializer_class = NotificationSerializer

    def post(self, request):
        changed = mark_all_read(request.user)
        return Response({"unread": 0, "marked": changed})


class NotificationPreferenceView(APIView):
    """Read or change the email, SMS and reminder choices for the signed-in account."""

    serializer_class = NotificationPreferenceSerializer

    def get(self, request):
        preference = NotificationPreference.for_user(request.user)
        return Response(NotificationPreferenceSerializer(preference).data)

    def put(self, request):
        preference = NotificationPreference.for_user(request.user)
        serializer = NotificationPreferenceSerializer(preference, data=request.data)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(serializer.data)

    def patch(self, request):
        preference = NotificationPreference.for_user(request.user)
        serializer = NotificationPreferenceSerializer(preference, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(serializer.data)
