"""Dependency injection wiring for the trips app.

Every object is created here, once, and handed to whoever needs it. No class
builds its own dependencies, so any of them can be swapped for a fake in a test.
Called from urls.py before the first request is served, never inside a request.
"""

from django.conf import settings
from django.core.cache import cache

from trips.clients.route_api_client import RouteApiClient
from trips.interactors.plan_trip_interactor import PlanTripInteractor
from trips.repositories.place_repository import PlaceRepository
from trips.repositories.station_repository import StationRepository
from trips.services.fuel_stop_planner_service import FuelStopPlannerService
from trips.services.location_service import LocationService
from trips.services.route_service import RouteService
from trips.services.stations_near_route_service import StationsNearRouteService


def build_plan_trip_interactor() -> PlanTripInteractor:
    return PlanTripInteractor(
        location_service=LocationService(place_repository=PlaceRepository()),
        route_service=RouteService(
            route_api_client=RouteApiClient(base_url=settings.ROUTE_API_URL),
            cache=cache,
            cache_seconds=settings.ROUTE_CACHE_SECONDS,
        ),
        stations_near_route_service=StationsNearRouteService(
            station_repository=StationRepository(),
            max_detour_miles=settings.MAX_DETOUR_MILES,
        ),
        fuel_stop_planner_service=FuelStopPlannerService(
            tank_range_miles=settings.TANK_RANGE_MILES,
            miles_per_gallon=settings.MILES_PER_GALLON,
            min_purchase_gallons=settings.MIN_PURCHASE_GALLONS,
        ),
    )
