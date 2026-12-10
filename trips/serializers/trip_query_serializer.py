"""What a request to GET /api/route/ must contain."""

from rest_framework import serializers


class TripQuerySerializer(serializers.Serializer):
    start = serializers.CharField(max_length=100, help_text='US city and state code, e.g. "New York, NY"')
    finish = serializers.CharField(max_length=100, help_text='US city and state code, e.g. "Los Angeles, CA"')
