"""Decides where to buy fuel along a fixed route, and how much. Plain Python, no Django.

The total fuel needed is fixed by the distance, so the only way to save money is
to buy more of it where it is cheap. The rule, applied at every station in order:

  * Look ahead one full tank of driving.
  * If a cheaper station (or the finish) can be reached, buy only enough to get there.
  * Otherwise this is the cheapest fuel for the whole next tank, so fill up.

The truck starts with a full tank.

Followed exactly, that rule gives the lowest possible cost, but it can ask the driver
to stop for one gallon to save a cent. One optional limit keeps the plan practical:

  * min_purchase_gallons - a stop is not worth less than this many gallons. A tiny
    top-up is skipped when the tank still reaches the next station, and a tiny
    "just enough" purchase is rounded up to this amount.

With the limit at zero the plan is the mathematically cheapest one.
"""

from decimal import Decimal
from itertools import pairwise

from trips.contracts.trip_contracts import FuelStop, StationOnRoute
from trips.exceptions import NoReachableStation


class FuelStopPlannerService:
    def __init__(self, tank_range_miles: float, miles_per_gallon: float, min_purchase_gallons: float = 0.0):
        self.tank_range_miles = tank_range_miles
        self.miles_per_gallon = miles_per_gallon
        self._min_purchase_miles = min_purchase_gallons * miles_per_gallon

    def plan(self, stations: list[StationOnRoute], trip_miles: float) -> list[FuelStop]:
        """Return the fuel stops for a truck that starts with a full tank."""
        on_route = sorted((s for s in stations if 0 <= s.mile <= trip_miles), key=lambda s: s.mile)
        self._check_every_gap_is_drivable(on_route, trip_miles)

        stops: list[FuelStop] = []
        range_left = self.tank_range_miles  # miles of fuel in the tank right now
        position = 0.0

        for index, station in enumerate(on_route):
            range_left -= station.mile - position
            position = station.mile

            miles_to_buy = self._miles_to_buy(on_route, index, range_left, trip_miles)
            if miles_to_buy > 1e-9:
                gallons = Decimal(str(round(miles_to_buy / self.miles_per_gallon, 2)))
                cost = (gallons * station.price_per_gallon).quantize(Decimal("0.01"))
                stops.append(FuelStop(station.station_id, station.mile, station.price_per_gallon, gallons, cost))
                range_left += miles_to_buy

        return stops

    def _miles_to_buy(self, on_route: list[StationOnRoute], index: int, range_left: float, trip_miles: float) -> float:
        """How many miles' worth of fuel to buy at on_route[index], arriving with range_left."""
        station = on_route[index]
        space_in_tank = self.tank_range_miles - range_left
        next_point = on_route[index + 1].mile if index + 1 < len(on_route) else trip_miles
        can_reach_next_point = range_left >= next_point - station.mile

        target_mile = self._next_cheaper_point(on_route, index, trip_miles)
        miles_to_target = target_mile - station.mile

        if miles_to_target <= self.tank_range_miles:
            # Something cheaper (or the finish) is reachable: buy just enough to get there.
            miles_to_buy = max(0.0, miles_to_target - range_left)
            heading_to_finish = target_mile >= trip_miles
            if 0 < miles_to_buy < self._min_purchase_miles and not heading_to_finish:
                miles_to_buy = min(self._min_purchase_miles, space_in_tank)  # round a tiny purchase up
            return miles_to_buy

        # Nothing cheaper within a tank: fill up, unless it is only a tiny top-up.
        if space_in_tank < self._min_purchase_miles and can_reach_next_point:
            return 0.0  # not worth stopping; decide again at the next station
        return space_in_tank

    @staticmethod
    def _next_cheaper_point(on_route: list[StationOnRoute], index: int, trip_miles: float) -> float:
        """Mile of the next station cheaper than this one. The finish counts as cheaper,
        because fuel left in the tank at the finish is money wasted."""
        current = on_route[index]
        for later in on_route[index + 1 :]:
            if later.price_per_gallon < current.price_per_gallon:
                return later.mile
        return trip_miles

    def _check_every_gap_is_drivable(self, on_route: list[StationOnRoute], trip_miles: float) -> None:
        points = [0.0] + [s.mile for s in on_route] + [trip_miles]
        for start, end in pairwise(points):
            if end - start > self.tank_range_miles:
                raise NoReachableStation(
                    f"No fuel station between mile {start:.0f} and mile {end:.0f} of the route "
                    f"({end - start:.0f} miles), but a full tank only covers {self.tank_range_miles:.0f} miles."
                )
