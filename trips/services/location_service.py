"""Turns the text a user typed ("Dallas, TX") into a Location with coordinates.

Uses our own Place table, so it never calls an external API.
"""

import re

from trips.contracts.trip_contracts import Location
from trips.exceptions import InvalidLocation
from trips.place_names import clean_place_name
from trips.repositories.place_repository import PlaceRepository

CITY_AND_STATE = re.compile(r"\s*(.+?)\s*,\s*([A-Za-z]{2})\s*")


class LocationService:
    def __init__(self, place_repository: PlaceRepository):
        self._place_repository = place_repository

    def find(self, text: str) -> Location:
        match = CITY_AND_STATE.fullmatch(text or "")
        place = None
        if match:
            city, state = match.group(1), match.group(2).upper()
            place = self._place_repository.find(name=clean_place_name(city), state=state)
        if place is None:
            raise InvalidLocation(f'Could not find "{text}". Use a US city and state code, for example "Dallas, TX".')
        return Location(name=f"{city.strip().title()}, {place.state}", latitude=place.latitude, longitude=place.longitude)
