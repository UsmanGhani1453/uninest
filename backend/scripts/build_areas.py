"""Build app/data/lahore_areas.json: each Lahore area's map point and the nearest useful places.

Run from the backend folder: python -m scripts.build_areas
Inputs (OpenStreetMap data, © OpenStreetMap contributors, ODbL 1.0):
  data/osm/lahore_places.json  areas and universities, from the Overpass query in PLACES_QUERY
  data/osm/lahore_pois.json    parks, stations, hospitals, schools and shops, from GharMap's
                               OpenStreetMap step (github.com/iAmAbdullah01/gharmap, MIT)
To refresh lahore_places.json, send PLACES_QUERY to https://overpass-api.de/api/interpreter.
"""

import json
import math
from datetime import date
from pathlib import Path

BACKEND = Path(__file__).resolve().parent.parent
PLACES_FILE = BACKEND / "data" / "osm" / "lahore_places.json"
POIS_FILE = BACKEND / "data" / "osm" / "lahore_pois.json"
OUTPUT_FILE = BACKEND / "app" / "data" / "lahore_areas.json"

BBOX = "31.2,73.95,31.75,74.6"  # south, west, north, east
PLACES_QUERY = (
    "[out:json][timeout:120];("
    f'nwr["place"~"^(suburb|neighbourhood|quarter)$"]({BBOX});'
    f'nwr["amenity"="university"]({BBOX});'
    ");out center tags;"
)

# Larger places win when two share a name.
PLACE_RANK = {"suburb": 0, "quarter": 1, "neighbourhood": 2}
# Names students use that OpenStreetMap files under another name: alias -> OSM element ("type/id").
ALIASES = {
    "New Campus": "way/316465315",  # University of the Punjab, New Campus
    "DHA": "node/304964736",  # Defence Housing Authority
}
# What a listing page shows as nearby, and the GharMap kinds that feed each one.
NEARBY_KINDS = {"metro": ("metro", "rail"), "park": ("park",), "hospital": ("hospital",), "shopping": ("shopping",)}


def distance_m(lat1: float, lng1: float, lat2: float, lng2: float) -> float:
    """Great-circle distance in metres."""
    r = 6_371_000
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp, dl = p2 - p1, math.radians(lng2 - lng1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.asin(math.sqrt(a))


def english_name(tags: dict) -> str | None:
    name = (tags.get("name:en") or tags.get("name") or "").strip()
    # Skip names with no Latin letters (Urdu-only), since listings are written in English.
    if not name or not any("a" <= ch.lower() <= "z" for ch in name):
        return None
    return " ".join(word if word.isupper() else word[:1].upper() + word[1:] for word in name.split())


def point(element: dict) -> tuple[float, float]:
    where = element.get("center", element)
    return round(where["lat"], 5), round(where["lon"], 5)


def nearest(lat: float, lng: float, candidates: list[dict]) -> dict | None:
    best = min(candidates, key=lambda c: distance_m(lat, lng, c["lat"], c["lng"]), default=None)
    if best is None:
        return None
    # Keep the nearest place even when it only has an Urdu name; the page then shows its type alone.
    name = best["name"] if any("a" <= ch.lower() <= "z" for ch in best["name"]) else None
    return {"name": name, "m": int(round(distance_m(lat, lng, best["lat"], best["lng"]), -1))}


def build() -> dict:
    elements = json.loads(PLACES_FILE.read_text(encoding="utf-8"))["elements"]
    by_ref = {f"{e['type']}/{e['id']}": e for e in elements}

    universities, seen_universities = [], set()
    chosen: dict[str, tuple[int, dict]] = {}
    for element in elements:
        tags = element.get("tags", {})
        name = english_name(tags)
        if not name:
            continue
        lat, lng = point(element)
        if tags.get("amenity") == "university":
            if name.lower() not in seen_universities:
                seen_universities.add(name.lower())
                universities.append({"name": name, "lat": lat, "lng": lng})
            continue
        rank = PLACE_RANK.get(tags.get("place"), 9)
        key = name.lower()
        if key not in chosen or rank < chosen[key][0]:
            chosen[key] = (rank, {"name": name, "lat": lat, "lng": lng})

    for alias, ref in ALIASES.items():
        lat, lng = point(by_ref[ref])
        chosen.setdefault(alias.lower(), (0, {"name": alias, "lat": lat, "lng": lng}))

    pois = json.loads(POIS_FILE.read_text(encoding="utf-8"))
    groups = {
        label: [p for p in pois if p["k"] in kinds and p.get("name")]
        for label, kinds in NEARBY_KINDS.items()
    }
    groups["university"] = universities

    areas = []
    for _, area in sorted(chosen.values(), key=lambda item: item[1]["name"].lower()):
        nearby = {label: nearest(area["lat"], area["lng"], group) for label, group in groups.items()}
        areas.append({**area, "nearby": {k: v for k, v in nearby.items() if v}})

    return {
        "city": "Lahore",
        "built": date.today().isoformat(),
        "attribution": "© OpenStreetMap contributors",
        "licence": "ODbL 1.0 (https://opendatacommons.org/licenses/odbl/)",
        "areas": areas,
        "universities": sorted(universities, key=lambda u: u["name"].lower()),
    }


def main() -> None:
    data = build()
    OUTPUT_FILE.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT_FILE.write_text(json.dumps(data, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    size = OUTPUT_FILE.stat().st_size // 1024
    print(f"Wrote {len(data['areas'])} areas and {len(data['universities'])} universities to {OUTPUT_FILE} ({size} KB).")


if __name__ == "__main__":
    main()
