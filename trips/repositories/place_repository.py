"""Database access for Place. The ORM is used only in repositories."""

from django.db import models

from trips.models import Place


class PlaceRepository:
    def __init__(self, model: type[models.Model] = Place):
        self.model = model

    def find(self, name: str, state: str) -> Place | None:
        """name must already be cleaned with clean_place_name; state is the two-letter code."""
        return self.model.objects.filter(name=name, state=state).first()

    def replace_all(self, places: dict[tuple[str, str], tuple[float, float]]) -> int:
        """Swap the whole table for {(name, state): (latitude, longitude)}. Returns rows created."""
        self.model.objects.all().delete()
        created = self.model.objects.bulk_create(
            [
                self.model(name=name, state=state, latitude=latitude, longitude=longitude)
                for (name, state), (latitude, longitude) in places.items()
            ],
            batch_size=2000,
        )
        return len(created)
