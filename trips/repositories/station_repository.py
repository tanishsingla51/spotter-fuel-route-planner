"""Database access for Station. The ORM is used only in repositories."""

from django.db import models

from trips.models import Station

STATION_FIELDS = ("opis_id", "name", "address", "city", "state", "price_per_gallon", "latitude", "longitude")


class StationRepository:
    def __init__(self, model: type[models.Model] = Station):
        self.model = model

    def in_box(self, south: float, north: float, west: float, east: float) -> list[dict]:
        """Stations inside a latitude/longitude rectangle, as plain dictionaries.

        The database makes the first, cheap cut here, so a short trip never
        loads stations from the other side of the country.
        """
        return list(
            self.model.objects.filter(
                latitude__gte=south, latitude__lte=north, longitude__gte=west, longitude__lte=east
            ).values(*STATION_FIELDS)
        )

    def replace_all(self, stations: list[dict]) -> int:
        """Swap the whole table for the given rows (dictionaries with STATION_FIELDS). Returns rows created."""
        self.model.objects.all().delete()
        created = self.model.objects.bulk_create([self.model(**row) for row in stations], batch_size=2000)
        return len(created)
