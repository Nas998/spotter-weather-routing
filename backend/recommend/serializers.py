from datetime import timedelta

from django.utils import timezone
from rest_framework import serializers


class RecommendRequestSerializer(serializers.Serializer):
    origin = serializers.CharField(max_length=200)
    destination = serializers.CharField(max_length=200)
    # Optional lat/lon from the autocomplete suggestion. When the user picks
    # a suggestion the frontend sends the exact coordinates so we skip the
    # geocode round-trip and use exactly what they picked (resolves the
    # "Springfield in IL vs MO vs MA" ambiguity). If missing we fall back to
    # geocoding the string.
    origin_lat = serializers.FloatField(required=False, allow_null=True)
    origin_lon = serializers.FloatField(required=False, allow_null=True)
    destination_lat = serializers.FloatField(required=False, allow_null=True)
    destination_lon = serializers.FloatField(required=False, allow_null=True)
    departure_at = serializers.DateTimeField()
    load_lb = serializers.FloatField(min_value=0)
    sample_mode = serializers.ChoiceField(
        choices=[("auto", "auto"), ("10", "10"), ("25", "25"), ("50", "50")],
        default="auto",
        required=False,
    )

    def validate_departure_at(self, value):
        # Open-Meteo only serves forecasts, not historical data. A past
        # departure would mark every checkpoint as Unknown and silently fall
        # back to ranking by duration, which is misleading. Reject it.
        # 10-min grace so a round-tripped "default" departure doesn't trip the
        # check while the request is in flight.
        if value < timezone.now() - timedelta(minutes=10):
            raise serializers.ValidationError(
                "Departure time is in the past. Open-Meteo only provides "
                "forecasts, so weather can't be sampled — pick a time from "
                "now onward."
            )
        return value
