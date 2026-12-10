"""Load the two data files into the database. Run once: python manage.py load_stations

1. US Census places file  -> Place   (city + state -> latitude/longitude)
2. Fuel price file        -> Station (cleaned, de-duplicated, with coordinates)

The fuel file has no coordinates, so each station gets the coordinates of its
city. Doing this once here is what keeps every API request fast.
"""

import csv
import re
from decimal import Decimal
from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand
from django.db import transaction

from trips.place_names import clean_place_name
from trips.repositories.place_repository import PlaceRepository
from trips.repositories.station_repository import StationRepository

DATA_DIR = Path(settings.BASE_DIR) / "data"


def census_city_name(raw_name: str) -> str:
    """The Census adds a lower-case type word: "Oklahoma City city" -> "Oklahoma City"."""
    words = re.sub(r"\s*\(balance\)$", "", raw_name).split()
    while len(words) > 1 and (words[-1].islower() or words[-1] == "CDP"):
        words.pop()
    return " ".join(words)


def read_places(path: Path) -> dict[tuple[str, str], tuple[float, float]]:
    """Return {(clean city name, state): (latitude, longitude)}."""
    with open(path, encoding="utf-8-sig", newline="") as handle:
        rows = [
            {key.strip(): value.strip() for key, value in row.items()}
            for row in csv.DictReader(handle, delimiter="|")
        ]
    # Biggest places first, so when two places share a name the larger one wins.
    rows.sort(key=lambda row: int(row["ALAND"]), reverse=True)

    places: dict[tuple[str, str], tuple[float, float]] = {}
    merged_names = []
    for row in rows:
        city = census_city_name(row["NAME"])
        coordinates = (float(row["INTPTLAT"]), float(row["INTPTLONG"]))
        places.setdefault((clean_place_name(city), row["USPS"]), coordinates)
        if "-" in city:  # "Nashville-Davidson" is known to everyone as "Nashville"
            merged_names.append((city.split("-")[0], row["USPS"], coordinates))
    for city, state, coordinates in merged_names:
        places.setdefault((clean_place_name(city), state), coordinates)
    return places


def read_cheapest_price_per_station(path: Path, us_states: set[str]) -> tuple[dict[int, dict], int]:
    """Return ({station id: row with its lowest price}, number of non-US rows skipped)."""
    stations: dict[int, dict] = {}
    skipped_non_us = 0
    with open(path, encoding="utf-8-sig", newline="") as handle:
        for row in csv.DictReader(handle):
            state = row["State"].strip().upper()
            if state not in us_states:
                skipped_non_us += 1
                continue
            station_id = int(row["OPIS Truckstop ID"])
            price = Decimal(row["Retail Price"].strip()).quantize(Decimal("0.001"))
            known = stations.get(station_id)
            if known is None or price < known["price"]:
                stations[station_id] = {
                    "name": " ".join(row["Truckstop Name"].split()),
                    "address": " ".join(row["Address"].split()),
                    "city": row["City"].strip(),
                    "state": state,
                    "price": price,
                }
    return stations, skipped_non_us


class Command(BaseCommand):
    help = "Load US places and fuel stations (with coordinates) into the database."

    def add_arguments(self, parser):
        parser.add_argument("--fuel-file", default=str(DATA_DIR / "fuel_prices.csv"))
        parser.add_argument("--places-file", default=str(DATA_DIR / "us_places.txt"))

    @transaction.atomic  # all or nothing: a failed load never leaves half the data behind
    def handle(self, *args, **options):
        places = read_places(Path(options["places_file"]))
        us_states = {state for _, state in places}
        stations, skipped_non_us = read_cheapest_price_per_station(Path(options["fuel_file"]), us_states)

        places_loaded = PlaceRepository().replace_all(places)

        rows, no_coordinates = [], 0
        for station_id, row in stations.items():
            coordinates = places.get((clean_place_name(row["city"]), row["state"]))
            if coordinates is None:
                no_coordinates += 1
                continue
            rows.append(
                {
                    "opis_id": station_id,
                    "name": row["name"],
                    "address": row["address"],
                    "city": row["city"],
                    "state": row["state"],
                    "price_per_gallon": row["price"],
                    "latitude": coordinates[0],
                    "longitude": coordinates[1],
                }
            )
        stations_loaded = StationRepository().replace_all(rows)

        self.stdout.write(f"Places loaded:                    {places_loaded}")
        self.stdout.write(f"Non-US fuel rows skipped:         {skipped_non_us}")
        self.stdout.write(f"Unique US stations in the file:   {len(stations)}")
        self.stdout.write(f"Skipped, city not in places file: {no_coordinates}")
        self.stdout.write(self.style.SUCCESS(f"Stations loaded:                  {stations_loaded}"))
