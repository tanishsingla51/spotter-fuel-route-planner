from django.urls import path

from trips.factories.service_factory import build_plan_trip_interactor
from trips.views.trip_map_view import TripMapView
from trips.views.trip_route_view import TripRouteView

urlpatterns = [
    path(
        "api/route/",
        TripRouteView.as_view(plan_trip_interactor=build_plan_trip_interactor()),
        name="trip-route",
    ),
    path("map/", TripMapView.as_view(), name="trip-map"),
]
