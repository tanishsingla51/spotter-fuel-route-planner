from decimal import Decimal

from django.test import SimpleTestCase

from trips.contracts.trip_contracts import StationOnRoute
from trips.exceptions import NoReachableStation
from trips.services.fuel_stop_planner_service import FuelStopPlannerService


def station(station_id, mile, price):
    return StationOnRoute(station_id=station_id, mile=mile, price_per_gallon=Decimal(price))


def plan(stations, trip_miles, min_purchase_gallons=0):
    planner = FuelStopPlannerService(tank_range_miles=500, miles_per_gallon=10, min_purchase_gallons=min_purchase_gallons)
    return planner.plan(stations, trip_miles)


class FuelStopPlannerServiceTests(SimpleTestCase):
    # --- cannot be done ---

    def test_gap_longer_than_one_tank_is_an_error(self):
        with self.assertRaises(NoReachableStation):
            plan([station(1, 100, "3.00")], trip_miles=900)

    def test_no_stations_on_a_long_trip_is_an_error(self):
        with self.assertRaises(NoReachableStation):
            plan([], trip_miles=501)

    # --- edge cases ---

    def test_short_trip_needs_no_stop(self):
        self.assertEqual(plan([station(1, 100, "3.00")], trip_miles=400), [])

    def test_trip_of_exactly_one_tank_needs_no_stop(self):
        self.assertEqual(plan([], trip_miles=500), [])

    def test_stations_beyond_the_finish_are_ignored(self):
        self.assertEqual(plan([station(1, 450, "1.00")], trip_miles=400), [])

    def test_never_buys_more_than_needed_to_finish(self):
        stops = plan([station(1, 400, "2.00")], trip_miles=600)
        self.assertEqual([(s.gallons, s.cost) for s in stops], [(Decimal("10.0"), Decimal("20.00"))])

    # --- the two examples worked by hand ---

    def test_buys_little_at_the_expensive_station_and_more_at_the_cheap_one(self):
        stops = plan([station(1, 400, "3.80"), station(2, 600, "3.00")], trip_miles=900)
        self.assertEqual([(s.station_id, s.gallons, s.cost) for s in stops],
                         [(1, Decimal("10.0"), Decimal("38.00")), (2, Decimal("30.0"), Decimal("90.00"))])
        self.assertEqual(sum(s.cost for s in stops), Decimal("128.00"))

    def test_fills_up_when_the_next_station_is_more_expensive(self):
        stops = plan([station(1, 300, "3.00"), station(2, 700, "3.50")], trip_miles=900)
        self.assertEqual([(s.station_id, s.gallons, s.cost) for s in stops],
                         [(1, Decimal("30.0"), Decimal("90.00")), (2, Decimal("10.0"), Decimal("35.00"))])
        self.assertEqual(sum(s.cost for s in stops), Decimal("125.00"))

    def test_skips_an_expensive_station_it_does_not_need(self):
        stops = plan([station(1, 200, "9.00"), station(2, 450, "3.00")], trip_miles=800)
        self.assertEqual([s.station_id for s in stops], [2])

    # --- the "do not stop for less than N gallons" limit ---

    def test_tiny_top_up_is_skipped_when_the_tank_reaches_the_next_station(self):
        stations = [station(1, 50, "3.00"), station(2, 400, "3.50")]
        cheapest = plan(stations, trip_miles=800)
        practical = plan(stations, trip_miles=800, min_purchase_gallons=10)
        self.assertEqual([(s.station_id, s.gallons) for s in cheapest], [(1, Decimal("5.0")), (2, Decimal("25.0"))])
        self.assertEqual([(s.station_id, s.gallons) for s in practical], [(2, Decimal("30.0"))])

    def test_tiny_just_enough_purchase_is_rounded_up(self):
        stations = [station(1, 450, "3.50"), station(2, 520, "3.00")]
        cheapest = plan(stations, trip_miles=900)
        practical = plan(stations, trip_miles=900, min_purchase_gallons=10)
        self.assertEqual([s.gallons for s in cheapest], [Decimal("2.0"), Decimal("38.0")])
        self.assertEqual([s.gallons for s in practical], [Decimal("10.0"), Decimal("30.0")])

    def test_limit_costs_a_little_more_but_never_less_than_the_cheapest_plan(self):
        stations = [station(1, 50, "3.00"), station(2, 400, "3.50")]
        cheapest = sum(s.cost for s in plan(stations, trip_miles=800))
        practical = sum(s.cost for s in plan(stations, trip_miles=800, min_purchase_gallons=10))
        self.assertEqual((cheapest, practical), (Decimal("102.50"), Decimal("105.00")))

    def test_tank_never_runs_dry_and_never_overfills(self):
        stations = [station(i, mile, price) for i, (mile, price) in enumerate(
            [(120, "3.40"), (310, "3.10"), (480, "3.90"), (700, "2.95"), (990, "3.60"), (1300, "3.05"), (1650, "3.30")])]
        trip_miles = 2000
        for min_purchase_gallons in (0, 10, 25):
            with self.subTest(min_purchase_gallons=min_purchase_gallons):
                stops = {s.mile: float(s.gallons) * 10 for s in plan(stations, trip_miles, min_purchase_gallons)}
                range_left, position = 500.0, 0.0
                for mile in sorted(s.mile for s in stations) + [trip_miles]:
                    range_left -= mile - position
                    position = mile
                    self.assertGreaterEqual(range_left, -1e-6, f"ran dry before mile {mile}")
                    range_left += stops.get(mile, 0.0)
                    self.assertLessEqual(range_left, 500 + 1e-6, f"overfilled at mile {mile}")
