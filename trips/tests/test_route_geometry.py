import numpy as np
from django.test import SimpleTestCase

from trips.services.route_geometry import find_stations_near_route, mile_markers, thin_route

# A straight west-to-east road along latitude 35, one point every 0.01 degree of longitude.
ROAD_LNG = np.arange(-100.0, -90.0, 0.01)
ROAD_LAT = np.full_like(ROAD_LNG, 35.0)
ONE_MILE_IN_LAT_DEGREES = 1 / 69.05


class MileMarkerTests(SimpleTestCase):
    def test_one_degree_of_latitude_is_about_69_miles(self):
        miles = mile_markers([35.0, 36.0], [-100.0, -100.0])
        self.assertAlmostEqual(miles[-1], 69.1, delta=0.2)

    def test_markers_start_at_zero_and_only_grow(self):
        miles = mile_markers(ROAD_LAT, ROAD_LNG)
        self.assertEqual(miles[0], 0.0)
        self.assertTrue(np.all(np.diff(miles) > 0))


class ThinRouteTests(SimpleTestCase):
    def test_keeps_first_and_last_point_and_about_one_point_per_mile(self):
        lat, lng, miles = thin_route(ROAD_LAT, ROAD_LNG, spacing_miles=1.0)
        full_miles = mile_markers(ROAD_LAT, ROAD_LNG)
        self.assertEqual((lng[0], lng[-1]), (ROAD_LNG[0], ROAD_LNG[-1]))
        self.assertAlmostEqual(miles[-1], full_miles[-1])
        self.assertLess(len(lat), len(ROAD_LAT))
        self.assertLess(np.diff(miles).max(), 2.0)


class FindStationsNearRouteTests(SimpleTestCase):
    def setUp(self):
        self.lat, self.lng, self.miles = thin_route(ROAD_LAT, ROAD_LNG)

    def find(self, station_lat, station_lng, max_detour_miles=5):
        return find_stations_near_route(self.lat, self.lng, self.miles, station_lat, station_lng, max_detour_miles)

    def test_station_far_from_the_road_is_left_out(self):
        twenty_miles_north = 35.0 + 20 * ONE_MILE_IN_LAT_DEGREES
        indexes, _, _ = self.find([twenty_miles_north], [-95.0])
        self.assertEqual(len(indexes), 0)

    def test_station_just_outside_and_just_inside_the_limit(self):
        six_miles, four_miles = 35.0 + 6 * ONE_MILE_IN_LAT_DEGREES, 35.0 + 4 * ONE_MILE_IN_LAT_DEGREES
        indexes, _, detours = self.find([six_miles, four_miles], [-95.0, -95.0])
        self.assertEqual(indexes.tolist(), [1])
        self.assertAlmostEqual(detours[0], 4.0, delta=0.6)

    def test_station_on_the_road_gets_the_right_mile_marker(self):
        halfway_mile = mile_markers([35.0, 35.0], [-100.0, -95.0])[-1]
        indexes, miles, detours = self.find([35.0], [-95.0])
        self.assertEqual(indexes.tolist(), [0])
        self.assertAlmostEqual(miles[0], halfway_mile, delta=1.0)
        self.assertLess(detours[0], 0.6)

    def test_no_stations_returns_empty_arrays(self):
        indexes, miles, detours = self.find([], [])
        self.assertEqual((len(indexes), len(miles), len(detours)), (0, 0, 0))
