"""The shapes of data passed between layers. Plain dataclasses, no behaviour.

Naming each shape means a layer can say exactly what it takes and returns,
instead of passing loose dictionaries around.
"""

from dataclasses import dataclass
from decimal import Decimal


@dataclass(frozen=True)
class Location:
    name: str                 # "Dallas, TX"
    latitude: float
    longitude: float


@dataclass(frozen=True)
class RawRoute:
    """A route exactly as the routing API returned it (tens of thousands of points)."""

    distance_miles: float
    duration_hours: float
    latitudes: list[float]
    longitudes: list[float]


@dataclass(frozen=True)
class Route:
    """A route thinned to about one point per mile, each point with its mile marker."""

    distance_miles: float
    duration_hours: float
    latitudes: list[float]
    longitudes: list[float]
    miles: list[float]        # miles[i] = distance driven from the start to point i


@dataclass(frozen=True)
class NearbyStation:
    """A station close enough to the route to be worth considering."""

    opis_id: int
    name: str
    address: str
    city: str
    state: str
    price_per_gallon: Decimal
    latitude: float
    longitude: float
    mile: float               # where on the route it sits
    miles_off_route: float


@dataclass(frozen=True)
class StationOnRoute:
    """All the fuel algorithm needs to know about a station."""

    station_id: int
    mile: float
    price_per_gallon: Decimal


@dataclass(frozen=True)
class FuelStop:
    """One purchase decided by the fuel algorithm."""

    station_id: int
    mile: float
    price_per_gallon: Decimal
    gallons: Decimal
    cost: Decimal


@dataclass(frozen=True)
class PlannedStop:
    """A fuel stop with everything the API response shows about it."""

    stop: int
    name: str
    address: str
    city: str
    state: str
    mile_on_route: float
    miles_off_route: float
    price_per_gallon: Decimal
    gallons: Decimal
    cost: Decimal
    latitude: float
    longitude: float


@dataclass(frozen=True)
class FuelSummary:
    total_cost: Decimal
    gallons_bought: Decimal
    number_of_stops: int
    miles_per_gallon: float
    tank_range_miles: float
    assumption: str


@dataclass(frozen=True)
class TripPlan:
    """The complete answer for one trip."""

    start: Location
    finish: Location
    distance_miles: float
    duration_hours: float
    fuel: FuelSummary
    fuel_stops: list[PlannedStop]
    route: Route
    route_api_calls: int      # 1 when the routing API was called, 0 when the route came from the cache
