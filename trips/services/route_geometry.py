"""Pure geometry on a route. No Django, no database, only numpy.

A route is a list of points. For every station we find its nearest route point:
  * the distance to that point says whether the station is close enough;
  * that point's mile marker becomes the station's position on the route.

numpy does the arithmetic for thousands of stations and points at once.
"""

import numpy as np

EARTH_RADIUS_MILES = 3958.8
MILES_PER_DEGREE = 69.05  # one degree of latitude, anywhere on earth


def mile_markers(latitudes, longitudes) -> np.ndarray:
    """Distance driven from the start to each route point (first is 0)."""
    lat = np.radians(np.asarray(latitudes, dtype=float))
    lng = np.radians(np.asarray(longitudes, dtype=float))
    # Haversine formula: distance between each point and the next, on a sphere.
    a = np.sin(np.diff(lat) / 2) ** 2 + np.cos(lat[:-1]) * np.cos(lat[1:]) * np.sin(np.diff(lng) / 2) ** 2
    steps = 2 * EARTH_RADIUS_MILES * np.arcsin(np.sqrt(a))
    return np.concatenate(([0.0], np.cumsum(steps)))


def thin_route(latitudes, longitudes, spacing_miles: float = 1.0):
    """Keep roughly one point per mile. A cross-country route arrives with ~35,000
    points; ~2,800 are plenty for finding stations and for drawing the map.

    Returns (latitudes, longitudes, mile markers) as numpy arrays.
    """
    lat = np.asarray(latitudes, dtype=float)
    lng = np.asarray(longitudes, dtype=float)
    miles = mile_markers(lat, lng)
    wanted = np.arange(0.0, miles[-1], spacing_miles)
    keep = np.unique(np.append(np.searchsorted(miles, wanted), len(miles) - 1))
    return lat[keep], lng[keep], miles[keep]


def find_stations_near_route(route_lat, route_lng, route_miles, station_lat, station_lng, max_detour_miles: float):
    """Return three arrays, one entry per station that is close enough:
    (index into the station arrays, mile along the route, distance from the route).
    """
    route_lat, route_lng, route_miles = np.asarray(route_lat), np.asarray(route_lng), np.asarray(route_miles)
    station_lat, station_lng = np.asarray(station_lat, dtype=float), np.asarray(station_lng, dtype=float)
    every_station = np.arange(len(station_lat))

    found_index, found_mile, found_detour = [], [], []
    for chunk in np.array_split(every_station, max(1, len(every_station) // 400)):  # chunks keep memory small
        if len(chunk) == 0:
            continue
        lat = station_lat[chunk][:, None]  # column of stations against a row of route points
        lng = station_lng[chunk][:, None]
        # Over a few miles the earth is practically flat, so plain Pythagoras is accurate
        # and much faster than the sphere formula. Longitude degrees shrink away from the equator.
        north_south = (lat - route_lat[None, :]) * MILES_PER_DEGREE
        east_west = (lng - route_lng[None, :]) * MILES_PER_DEGREE * np.cos(np.radians(lat))
        distance = np.sqrt(north_south**2 + east_west**2)

        nearest_point = distance.argmin(axis=1)
        detour = distance[np.arange(len(chunk)), nearest_point]
        close = detour <= max_detour_miles
        found_index.append(chunk[close])
        found_mile.append(route_miles[nearest_point[close]])
        found_detour.append(detour[close])

    if not found_index:
        return np.array([], dtype=int), np.array([]), np.array([])
    return np.concatenate(found_index), np.concatenate(found_mile), np.concatenate(found_detour)
