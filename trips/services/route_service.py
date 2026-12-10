"""Gets the route for a trip: from the cache when possible, otherwise ONE routing API call."""

from trips.clients.route_api_client import RouteApiClient
from trips.contracts.trip_contracts import Location, Route
from trips.services.route_geometry import thin_route


class RouteService:
    def __init__(self, route_api_client: RouteApiClient, cache, cache_seconds: int):
        self._route_api_client = route_api_client
        self._cache = cache
        self._cache_seconds = cache_seconds

    def get(self, start: Location, finish: Location) -> tuple[Route, int]:
        """Return (route, number of external calls made). A repeated trip costs zero calls."""
        key = self._cache_key(start, finish)
        route = self._cache.get(key)
        if route is not None:
            return route, 0

        raw = self._route_api_client.fetch_route(start, finish)
        latitudes, longitudes, miles = thin_route(raw.latitudes, raw.longitudes)
        # Our point-to-point mile markers come out slightly short of the real road distance,
        # so stretch them to end exactly at the distance the routing API reported.
        miles = miles * (raw.distance_miles / miles[-1])
        route = Route(
            distance_miles=raw.distance_miles,
            duration_hours=raw.duration_hours,
            latitudes=latitudes.tolist(),
            longitudes=longitudes.tolist(),
            miles=miles.tolist(),
        )
        self._cache.set(key, route, self._cache_seconds)
        return route, 1

    @staticmethod
    def _cache_key(start: Location, finish: Location) -> str:
        """Built from coordinates, so "dallas,tx" and "Dallas, TX" share one entry.
        Start comes before finish on purpose: A->B and B->A are different drives."""
        return f"route:{start.latitude:.4f},{start.longitude:.4f}:{finish.latitude:.4f},{finish.longitude:.4f}"
