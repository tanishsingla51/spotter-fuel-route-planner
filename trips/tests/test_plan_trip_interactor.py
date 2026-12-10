"""The interactor tested with hand-made fakes: no database, no network, no mock.patch.

This works because every dependency is injected, so a fake can stand in for the
real repository, routing client and cache.
"""

from decimal import Decimal
from types import SimpleNamespace

import numpy as np
from django.test import SimpleTestCase

from trips.contracts.trip_contracts import RawRoute
from trips.exceptions import InvalidLocation
from trips.interactors.plan_trip_interactor import PlanTripInteractor
from trips.services.fuel_stop_planner_service import FuelStopPlannerService
from trips.services.location_service import LocationService
from trips.services.route_geometry import mile_markers
from trips.services.route_service import RouteService
from trips.services.stations_near_route_service import StationsNearRouteService

# A straight road along latitude 35, about 906 miles long.
ROAD_LNG = np.arange(-100.0, -84.0, 0.01)
ROAD_LAT = np.full_like(ROAD_LNG, 35.0)
ROAD_MILES = float(mile_markers(ROAD_LAT, ROAD_LNG)[-1])


class FakePlaceRepository:
    PLACES = {("westville", "TX"): (35.0, -100.0), ("eastville", "GA"): (35.0, -84.01)}

    def find(self, name, state):
        if (name, state) not in self.PLACES:
            return None
        latitude, longitude = self.PLACES[(name, state)]
        return SimpleNamespace(name=name, state=state, latitude=latitude, longitude=longitude)


class FakeStationRepository:
    def __init__(self, rows):
        self.rows = rows

    def in_box(self, south, north, west, east):
        return [r for r in self.rows if south <= r["latitude"] <= north and west <= r["longitude"] <= east]


class FakeRouteApiClient:
    def __init__(self):
        self.calls = 0

    def fetch_route(self, start, finish):
        self.calls += 1
        return RawRoute(ROAD_MILES, 14.0, ROAD_LAT.tolist(), ROAD_LNG.tolist())


class FakeCache:
    def __init__(self):
        self.data = {}

    def get(self, key):
        return self.data.get(key)

    def set(self, key, value, timeout):
        self.data[key] = value


def station_row(opis_id, longitude, price):
    return {
        "opis_id": opis_id, "name": f"Station {opis_id}", "address": "I-40", "city": f"Town {opis_id}", "state": "OK",
        "price_per_gallon": Decimal(price), "latitude": 35.0, "longitude": longitude,
    }


class PlanTripInteractorTests(SimpleTestCase):
    def setUp(self):
        self.route_api_client = FakeRouteApiClient()
        self.interactor = PlanTripInteractor(
            location_service=LocationService(FakePlaceRepository()),
            route_service=RouteService(self.route_api_client, FakeCache(), cache_seconds=60),
            stations_near_route_service=StationsNearRouteService(
                FakeStationRepository([station_row(1, -95.0, "3.80"), station_row(2, -92.0, "3.00")]),
                max_detour_miles=5,
            ),
            fuel_stop_planner_service=FuelStopPlannerService(tank_range_miles=500, miles_per_gallon=10),
        )

    def test_unknown_place_fails_before_any_route_call(self):
        with self.assertRaises(InvalidLocation):
            self.interactor.execute("Nowhere, ZZ", "Eastville, GA")
        self.assertEqual(self.route_api_client.calls, 0)

    def test_plans_the_trip_and_buys_at_the_cheaper_station(self):
        plan = self.interactor.execute("Westville, TX", "Eastville, GA")
        self.assertEqual(plan.start.name, "Westville, TX")
        self.assertEqual([stop.name for stop in plan.fuel_stops], ["Station 2"])
        self.assertEqual(plan.fuel.total_cost, plan.fuel_stops[0].cost)
        self.assertEqual(plan.route_api_calls, 1)

    def test_a_repeated_trip_makes_no_second_route_call(self):
        self.interactor.execute("Westville, TX", "Eastville, GA")
        second = self.interactor.execute("Westville, TX", "Eastville, GA")
        self.assertEqual((second.route_api_calls, self.route_api_client.calls), (0, 1))
