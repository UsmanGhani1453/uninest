"""Lahore areas from OpenStreetMap (© OpenStreetMap contributors, ODbL): a map point and nearby places per area.

The data is built by scripts/build_areas.py. A listing has no map pin of its own yet, so its
location is its area's point, and the listing response marks it as approximate.
"""

import json
import re
from functools import lru_cache
from pathlib import Path

AREAS_FILE = Path(__file__).resolve().parent.parent / "data" / "lahore_areas.json"


def normalize(name: str) -> str:
    """Lower-case, single spaces, and without a trailing ", Lahore"."""
    name = re.sub(r"\s+", " ", name.strip().lower())
    return re.sub(r",? *lahore$", "", name).strip()


@lru_cache(maxsize=1)
def _data() -> dict:
    return json.loads(AREAS_FILE.read_text(encoding="utf-8"))


@lru_cache(maxsize=1)
def _index() -> dict[str, dict]:
    return {normalize(area["name"]): area for area in _data()["areas"]}


def find_area(name: str) -> dict | None:
    """The area with this name, or None when it isn't one UniNest can place on the map."""
    return _index().get(normalize(name))


def area_names() -> list[str]:
    return [area["name"] for area in _data()["areas"]]


def attribution() -> str:
    return _data()["attribution"]
