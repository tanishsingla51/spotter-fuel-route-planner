from django.db import models


class Place(models.Model):
    """A US city or town and where it is on the map.

    Loaded once from the US Census places file. Used to turn "Dallas, TX"
    into coordinates without calling any external API.
    """

    name = models.CharField(max_length=120)            # cleaned, lower-case: "dallas"
    state = models.CharField(max_length=2)             # "TX"
    latitude = models.FloatField()
    longitude = models.FloatField()

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["name", "state"], name="unique_place_per_state"),
        ]

    def __str__(self):
        return f"{self.name}, {self.state}"


class Station(models.Model):
    """A truck stop from the fuel price file, with coordinates added at load time."""

    opis_id = models.IntegerField(unique=True)         # the file's own station id
    name = models.CharField(max_length=120)
    address = models.CharField(max_length=200)
    city = models.CharField(max_length=120)
    state = models.CharField(max_length=2)
    price_per_gallon = models.DecimalField(max_digits=6, decimal_places=3)
    # Not in the file. Copied from the station's city in Place.
    latitude = models.FloatField()
    longitude = models.FloatField()

    def __str__(self):
        return f"{self.name} ({self.city}, {self.state}) ${self.price_per_gallon}"
