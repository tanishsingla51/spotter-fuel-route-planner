"""The only place that talks to the external routing API (OSRM, free, no key).

One request per trip: it returns the driving distance and the route as a long
list of points.
"""

import requests

from trips.contracts.trip_contracts import Location, RawRoute
from trips.exceptions import RouteApiError

METERS_PER_MILE = 1609.344


class RouteApiClient:
    def __init__(self, base_url: str, timeout_seconds: float = 20):
        self._base_url = base_url.rstrip("/")
        self._timeout_seconds = timeout_seconds

    def fetch_route(self, start: Location, finish: Location) -> RawRoute:
        """Makes exactly one HTTP call."""
        # OSRM wants longitude first.
        points = f"{start.longitude},{start.latitude};{finish.longitude},{finish.latitude}"
        url = f"{self._base_url}/route/v1/driving/{points}"
        try:
            response = requests.get(
                url, params={"overview": "full", "geometries": "geojson"}, timeout=self._timeout_seconds
            )
            body = response.json()
        except (requests.RequestException, ValueError) as error:
            raise RouteApiError(f"Could not reach the routing service: {error}") from error

        if response.status_code != 200 or body.get("code") != "Ok" or not body.get("routes"):
            reason = body.get("message") or body.get("code") or f"HTTP {response.status_code}"
            raise RouteApiError(f"The routing service could not build a route: {reason}")

        best = body["routes"][0]
        line = best["geometry"]["coordinates"]  # [[longitude, latitude], ...]
        return RawRoute(
            distance_miles=best["distance"] / METERS_PER_MILE,
            duration_hours=best["duration"] / 3600,
            latitudes=[point[1] for point in line],
            longitudes=[point[0] for point in line],
        )
