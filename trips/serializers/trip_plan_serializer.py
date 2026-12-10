"""Turns a TripPlan into the JSON the API returns. The only place that knows the response shape."""

from rest_framework import serializers


class LocationSerializer(serializers.Serializer):
    name = serializers.CharField()
    latitude = serializers.FloatField()
    longitude = serializers.FloatField()


class FuelSummarySerializer(serializers.Serializer):
    total_cost = serializers.DecimalField(max_digits=12, decimal_places=2)
    gallons_bought = serializers.DecimalField(max_digits=12, decimal_places=2)
    number_of_stops = serializers.IntegerField()
    miles_per_gallon = serializers.FloatField()
    tank_range_miles = serializers.FloatField()
    assumption = serializers.CharField()


class PlannedStopSerializer(serializers.Serializer):
    stop = serializers.IntegerField()
    name = serializers.CharField()
    address = serializers.CharField()
    city = serializers.CharField()
    state = serializers.CharField()
    mile_on_route = serializers.FloatField()
    miles_off_route = serializers.FloatField()
    price_per_gallon = serializers.DecimalField(max_digits=6, decimal_places=3)
    gallons = serializers.DecimalField(max_digits=8, decimal_places=2)
    cost = serializers.DecimalField(max_digits=10, decimal_places=2)
    latitude = serializers.FloatField()
    longitude = serializers.FloatField()


class TripPlanSerializer(serializers.Serializer):
    start = LocationSerializer()
    finish = LocationSerializer()
    distance_miles = serializers.FloatField()
    duration_hours = serializers.FloatField()
    fuel = FuelSummarySerializer()
    fuel_stops = PlannedStopSerializer(many=True)
    route = serializers.SerializerMethodField()
    route_api_calls = serializers.IntegerField()

    def get_route(self, plan) -> dict:
        """The route as a GeoJSON LineString. GeoJSON puts longitude first."""
        route = plan.route
        return {
            "type": "LineString",
            "coordinates": [
                [round(longitude, 5), round(latitude, 5)]
                for latitude, longitude in zip(route.latitudes, route.longitudes, strict=True)
            ],
        }
