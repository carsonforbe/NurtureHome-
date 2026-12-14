from rest_framework import generics
from rest_framework.permissions import AllowAny

from .models import Service, ServiceArea
from .serializers import ServiceAreaSerializer, ServiceSerializer


class ServiceListView(generics.ListAPIView):
    """Publicly readable catalogue. Inactive services are never exposed."""

    authentication_classes = []
    permission_classes = [AllowAny]
    serializer_class = ServiceSerializer
    pagination_class = None

    def get_queryset(self):
        queryset = Service.objects.filter(is_active=True)
        category = self.request.query_params.get("category")
        if category:
            queryset = queryset.filter(category=category)
        return queryset


class ServiceDetailView(generics.RetrieveAPIView):
    authentication_classes = []
    permission_classes = [AllowAny]
    serializer_class = ServiceSerializer
    lookup_field = "slug"
    queryset = Service.objects.filter(is_active=True)


class ServiceAreaListView(generics.ListAPIView):
    """Public list of covered Nairobi areas. Exact addresses are checked at booking."""

    authentication_classes = []
    permission_classes = [AllowAny]
    serializer_class = ServiceAreaSerializer
    pagination_class = None
    queryset = ServiceArea.objects.filter(is_active=True)
