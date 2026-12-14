from rest_framework import serializers

from .models import Service, ServiceArea


class ServiceAreaSerializer(serializers.ModelSerializer):
    has_coverage_zone = serializers.BooleanField(read_only=True)

    class Meta:
        model = ServiceArea
        fields = [
            "id",
            "name",
            "sub_county",
            "delivery_fee_kes",
            "latitude",
            "longitude",
            "radius_km",
            "has_coverage_zone",
        ]
        read_only_fields = fields


class ServiceSerializer(serializers.ModelSerializer):
    category_label = serializers.CharField(source="get_category_display", read_only=True)

    class Meta:
        model = Service
        fields = [
            "id",
            "name",
            "slug",
            "category",
            "category_label",
            "summary",
            "description",
            "duration_minutes",
            "price_kes",
            "preparation",
        ]
        read_only_fields = fields
