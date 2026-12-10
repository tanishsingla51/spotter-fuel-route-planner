from decimal import Decimal
from unittest.mock import patch

import numpy as np
from django.core.cache import cache
from django.test import TestCase

from trips.contracts.trip_contracts import RawRoute
from trips.exceptions import RouteApiError
from trips.models import Place, Station
from trips.services.route_geometry import mile_markers

# A made-up straight road along latitude 35 from "Westville, TX" to "Eastville, GA".
ROAD_LNG = np.arange(-100.0, -84.0, 0.01)
ROAD_LAT = np.full_like(ROAD_LNG, 35.0)
ROAD_MILES = float(mile_markers(ROAD_LAT, ROAD_LNG)[-1])  # about 906 miles
FAKE_ROUTE = RawRoute(distance_miles=ROAD_MILES, duration_hours=14.0, latitudes=ROAD_LAT.tolist(), longitudes=ROAD_LNG.tolist())

URL = "/api/route/"


def add_station(opis_id, longitude, price, latitude=35.0, name=None):
    return Station.objects.create(
        opis_id=opis_id, name=name or f"Station {opis_id}", address="I-40", city=f"Town {opis_id}", state="OK",
        price_per_gallon=Decimal(price), latitude=latitude, longitude=longitude,
    )


class TripApiTests(TestCase):
    def setUp(self):
        cache.clear()
        Place.objects.create(name="westville", state="TX", latitude=35.0, longitude=-100.0)
        Place.objects.create(name="eastville", state="GA", latitude=35.0, longitude=-84.01)
        patcher = patch("trips.clients.route_api_client.RouteApiClient.fetch_route", return_value=FAKE_ROUTE)
        self.fetch_route = patcher.start()
        self.addCleanup(patcher.stop)

    def get(self, start="Westville, TX", finish="Eastville, GA"):
        return self.client.get(URL, {"start": start, "finish": finish})

    # --- bad requests ---

    def test_missing_finish_is_400(self):
        response = self.client.get(URL, {"start": "Westville, TX"})
        self.assertEqual(response.status_code, 400)
        self.assertIn("finish", response.json())

    def test_unknown_city_is_400_and_makes_no_route_call(self):
        response = self.get(start="Nowhere, ZZ")
        self.assertEqual(response.status_code, 400)
        self.assertIn("Nowhere, ZZ", response.json()["error"])
        self.fetch_route.assert_not_called()

    def test_same_start_and_finish_is_400(self):
        self.assertEqual(self.get(finish="Westville, TX").status_code, 400)

    def test_no_station_within_one_tank_is_422(self):
        response = self.get()  # 906 miles and no stations at all
        self.assertEqual(response.status_code, 422)
        self.assertIn("No fuel station", response.json()["error"])

    def test_routing_service_down_is_502(self):
        self.fetch_route.side_effect = RouteApiError("Could not reach the routing service")
        self.assertEqual(self.get().status_code, 502)

    # --- edge cases ---

    def test_station_far_from_the_route_is_not_used(self):
        add_station(1, longitude=-92.0, price="3.00")
        add_station(2, longitude=-92.0, price="1.00", latitude=35.5)  # ~35 miles north, very cheap
        stops = self.get().json()["fuel_stops"]
        self.assertEqual([stop["name"] for stop in stops], ["Station 1"])

    def test_input_is_not_case_or_space_sensitive(self):
        add_station(1, longitude=-92.0, price="3.00")
        self.assertEqual(self.get(start="  westville,tx ", finish="EASTVILLE , ga").status_code, 200)

    # --- normal trips ---

    def test_trip_returns_stops_cost_route_and_map_link(self):
        add_station(1, longitude=-95.0, price="3.80")   # about mile 283
        add_station(2, longitude=-92.0, price="3.00")   # about mile 453, cheaper
        response = self.get()
        self.assertEqual(response.status_code, 200)
        body = response.json()

        self.assertAlmostEqual(body["distance_miles"], round(ROAD_MILES, 1))
        # With a full tank the truck can skip the expensive station and buy at the cheap one.
        self.assertEqual([stop["name"] for stop in body["fuel_stops"]], ["Station 2"])
        stop = body["fuel_stops"][0]
        miles_still_to_buy = ROAD_MILES - 500
        self.assertAlmostEqual(float(stop["gallons"]), miles_still_to_buy / 10, delta=0.2)
        self.assertEqual(Decimal(body["fuel"]["total_cost"]), Decimal(stop["cost"]))
        self.assertEqual(Decimal(stop["cost"]), (Decimal(stop["gallons"]) * Decimal("3.000")).quantize(Decimal("0.01")))

        self.assertEqual(body["route"]["type"], "LineString")
        self.assertEqual(body["route"]["coordinates"][0], [-100.0, 35.0])  # GeoJSON: longitude first
        self.assertIn("/map/?start=Westville", body["map_url"])

    def test_second_identical_request_uses_the_cache(self):
        add_station(1, longitude=-92.0, price="3.00")
        first, second = self.get().json(), self.get().json()
        self.assertEqual((first["route_api_calls"], second["route_api_calls"]), (1, 0))
        self.assertEqual(self.fetch_route.call_count, 1)
        self.assertEqual(first["fuel_stops"], second["fuel_stops"])

    def test_reverse_trip_is_a_separate_route(self):
        add_station(1, longitude=-92.0, price="3.00")
        self.get()
        self.get(start="Eastville, GA", finish="Westville, TX")
        self.assertEqual(self.fetch_route.call_count, 2)

    def test_map_page_loads(self):
        response = self.client.get("/map/", {"start": "Westville, TX", "finish": "Eastville, GA"})
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "leaflet")
