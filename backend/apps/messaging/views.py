from django.db.models import Q
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.permissions import IsAdmin
from apps.core.api_errors import BusinessError
from apps.core.pagination import paginate

from .models import MessageTemplate, OutboundMessage
from .serializers import MessageTemplateSerializer, OutboundMessageSerializer
from .services import retry_message, visit_reminders


def _message(message_id):
    message = OutboundMessage.objects.select_related("user", "appointment").filter(
        pk=message_id
    ).first()
    if message is None:
        raise BusinessError("Message not found.", code="message_not_found", status_code=404)
    return message


class DeliveryListView(APIView):
    """Administrator view of every email and SMS attempt."""

    permission_classes = [IsAdmin]
    serializer_class = OutboundMessageSerializer

    def get(self, request):
        queryset = OutboundMessage.objects.select_related("user", "appointment")
        channel = request.query_params.get("channel")
        if channel:
            queryset = queryset.filter(channel=channel)
        status_filter = request.query_params.get("status")
        if status_filter:
            queryset = queryset.filter(status=status_filter)
        kind = request.query_params.get("kind")
        if kind:
            queryset = queryset.filter(kind=kind)
        search = request.query_params.get("search", "").strip()
        if search:
            queryset = queryset.filter(
                Q(to_address__icontains=search)
                | Q(user__full_name__icontains=search)
                | Q(appointment__reference__icontains=search)
            )
        return paginate(request, queryset, OutboundMessageSerializer, default_size=25)


class DeliveryRetryView(APIView):
    permission_classes = [IsAdmin]
    serializer_class = OutboundMessageSerializer

    def post(self, request, message_id):
        message = _message(message_id)
        if message.status == "sent":
            raise BusinessError(
                "This message was already sent.", code="message_already_sent", status_code=409
            )
        if message.status == "suppressed":
            raise BusinessError(
                "The account holder turned this channel off. Do not resend.",
                code="message_suppressed",
                status_code=409,
            )
        message = retry_message(message)
        return Response(OutboundMessageSerializer(_message(message.pk)).data)


class ReminderRunView(APIView):
    """Queue reminders for upcoming visits now, instead of waiting for the scheduled task."""

    permission_classes = [IsAdmin]
    serializer_class = OutboundMessageSerializer

    def post(self, request):
        return Response(visit_reminders())


class MessageTemplateListView(APIView):
    permission_classes = [IsAdmin]
    serializer_class = MessageTemplateSerializer

    def get(self, request):
        queryset = MessageTemplate.objects.all()
        channel = request.query_params.get("channel")
        if channel:
            queryset = queryset.filter(channel=channel)
        return Response(MessageTemplateSerializer(queryset, many=True).data)


class MessageTemplateDetailView(APIView):
    permission_classes = [IsAdmin]
    serializer_class = MessageTemplateSerializer

    def get(self, request, template_id):
        template = MessageTemplate.objects.filter(pk=template_id).first()
        if template is None:
            raise BusinessError("Template not found.", code="template_not_found", status_code=404)
        return Response(MessageTemplateSerializer(template).data)

    def patch(self, request, template_id):
        template = MessageTemplate.objects.filter(pk=template_id).first()
        if template is None:
            raise BusinessError("Template not found.", code="template_not_found", status_code=404)
        serializer = MessageTemplateSerializer(template, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(serializer.data)
