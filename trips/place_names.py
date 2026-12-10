"""One shared way to clean a city name.

The data loader and the request handler must clean names the same way,
otherwise "Saint Louis" in one file never matches "St. Louis" in another.
"""

import re

_SHORT_FORMS = {"saint": "st", "mount": "mt", "fort": "ft"}


def clean_place_name(name: str) -> str:
    """ "  St. Louis " -> "st louis",  "Mc Calla" -> "mccalla",  "Fort Worth" -> "ft worth" """
    text = name.strip().lower().replace(".", "").replace("'", "")
    text = re.sub(r"^mc\s+", "mc", text)
    words = re.sub(r"[^a-z0-9]+", " ", text).split()
    return " ".join(_SHORT_FORMS.get(word, word) for word in words)
