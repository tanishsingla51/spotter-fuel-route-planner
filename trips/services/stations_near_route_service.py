"""Finds the stations worth considering for a route: close to it, cheapest one per town."""

from trips.contracts.trip_contracts import NearbyStation, Route
from trips.repositories.station_repository import StationRepository
from trips.services.route_geometry import MILES_PER_DEGREE, find_stations_near_route


class StationsNearRouteService:
    def __init__(self, station_repository: StationRepository, max_detour_miles: float):
        self._station_repository = station_repository
        self._max_detour_miles = max_detour_miles

    def find(self, route: Route) -> list[NearbyStation]:
        rows = self._stations_in_the_route_rectangle(route)
        if not rows:
            return []

        indexes, miles, detours = find_stations_near_route(
            route.latitudes, route.longitudes, route.miles,
            [row["latitude"] for row in rows], [row["longitude"] for row in rows],
            self._max_detour_miles,
        )

        # Every station in a town shares that town's coordinates, so only the cheapest one matters.
        cheapest_in_town: dict[tuple[float, float], NearbyStation] = {}
        for index, mile, detour in zip(indexes.tolist(), miles.tolist(), detours.tolist(), strict=True):
            row = rows[index]
            town = (row["latitude"], row["longitude"])
            known = cheapest_in_town.get(town)
            if known is None or row["price_per_gallon"] < known.price_per_gallon:
                cheapest_in_town[town] = NearbyStation(**row, mile=mile, miles_off_route=detour)
        return list(cheapest_in_town.values())

    def _stations_in_the_route_rectangle(self, route: Route) -> list[dict]:
        """First cut, done by the database: only stations inside the rectangle around the route."""
        # Doubled because a degree of longitude is shorter than a degree of latitude away from the equator.
        margin = self._max_detour_miles / MILES_PER_DEGREE * 2
        return self._station_repository.in_box(
            south=min(route.latitudes) - margin,
            north=max(route.latitudes) + margin,
            west=min(route.longitudes) - margin,
            east=max(route.longitudes) + margin,
        )
