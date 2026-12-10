"""GET /api/route/ - plan one trip.

The interactor is the conductor: it calls each service in order and assembles
the answer. It holds no geometry, no pricing rule and no database query itself.

  1. place names -> coordinates        LocationService          (database, no external call)
  2. coordinates -> route              RouteService             (cache, or ONE external call)
  3. route -> stations near it         StationsNearRouteService
  4. stations -> stops and cost        FuelStopPlannerService
"""

from decimal import Decimal

from trips.contracts.trip_contracts import (
    FuelStop,
    FuelSummary,
    Location,
    NearbyStation,
    PlannedStop,
    Route,
    StationOnRoute,
    TripPlan,
)
from trips.exceptions import InvalidLocation
from trips.services.fuel_stop_planner_service import FuelStopPlannerService
from trips.services.location_service import LocationService
from trips.services.route_service import RouteService
from trips.services.stations_near_route_service import StationsNearRouteService

FULL_TANK_ASSUMPTION = "The truck starts with a full tank; the cost covers fuel bought on the way."


class PlanTripInteractor:
    def __init__(
        self,
        location_service: LocationService,
        route_service: RouteService,
        stations_near_route_service: StationsNearRouteService,
        fuel_stop_planner_service: FuelStopPlannerService,
    ):
        self._location_service = location_service
        self._route_service = route_service
        self._stations_near_route_service = stations_near_route_service
        self._fuel_stop_planner_service = fuel_stop_planner_service

    def execute(self, start_text: str, finish_text: str) -> TripPlan:
        start = self._location_service.find(start_text)
        finish = self._location_service.find(finish_text)
        if (start.latitude, start.longitude) == (finish.latitude, finish.longitude):
            raise InvalidLocation("Start and finish are the same place.")

        route, route_api_calls = self._route_service.get(start, finish)
        stations = self._stations_near_route_service.find(route)
        stops = self._fuel_stop_planner_service.plan(
            [StationOnRoute(s.opis_id, s.mile, s.price_per_gallon) for s in stations],
            trip_miles=route.distance_miles,
        )
        return self._build_plan(start, finish, route, route_api_calls, stations, stops)

    def _build_plan(
        self,
        start: Location,
        finish: Location,
        route: Route,
        route_api_calls: int,
        stations: list[NearbyStation],
        stops: list[FuelStop],
    ) -> TripPlan:
        by_id = {station.opis_id: station for station in stations}
        planned_stops = []
        for number, stop in enumerate(stops, start=1):
            station = by_id[stop.station_id]
            planned_stops.append(
                PlannedStop(
                    stop=number,
                    name=station.name,
                    address=station.address,
                    city=station.city,
                    state=station.state,
                    mile_on_route=round(stop.mile, 1),
                    miles_off_route=round(station.miles_off_route, 1),
                    price_per_gallon=stop.price_per_gallon,
                    gallons=stop.gallons,
                    cost=stop.cost,
                    latitude=station.latitude,
                    longitude=station.longitude,
                )
            )
        return TripPlan(
            start=start,
            finish=finish,
            distance_miles=round(route.distance_miles, 1),
            duration_hours=round(route.duration_hours, 1),
            fuel=FuelSummary(
                total_cost=sum((stop.cost for stop in stops), Decimal("0.00")),
                gallons_bought=sum((stop.gallons for stop in stops), Decimal(0)),
                number_of_stops=len(stops),
                miles_per_gallon=self._fuel_stop_planner_service.miles_per_gallon,
                tank_range_miles=self._fuel_stop_planner_service.tank_range_miles,
                assumption=FULL_TANK_ASSUMPTION,
            ),
            fuel_stops=planned_stops,
            route=route,
            route_api_calls=route_api_calls,
        )
