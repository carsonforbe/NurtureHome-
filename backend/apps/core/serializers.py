from rest_framework import serializers


class EmptySerializer(serializers.Serializer):
    """Used for endpoints that take no body but still need schema metadata."""


class HealthSerializer(serializers.Serializer):
    status = serializers.CharField()
    database = serializers.CharField()
    cache = serializers.CharField()
