"""Search filters for amenities, which owners type freely ("WiFi", "wi-fi", "Fast internet")."""

from typing import Literal

AmenityFilter = Literal[
    "wifi", "meals", "laundry", "air_conditioning", "furnished", "attached_bath",
    "power_backup", "kitchen", "parking", "security",
]

_PATTERNS: dict[str, str] = {
    "wifi": r"\bwi[ -]?fi\b|\binternet\b",
    "meals": r"\bmeals?\b|\bmess\b|\bfood\b|\bbreakfast\b|\bdinner\b",
    "laundry": r"\blaundry\b|\bwashing\b",
    "air_conditioning": r"\bair[ -]?con|\ba\.?/?c\b",
    "furnished": r"\bfurnished\b",
    "attached_bath": r"\b(attached|private)\b.*\b(bath|wash)|\ben[ -]?suite\b",
    "power_backup": r"\bgenerator\b|\bups\b|\bsolar\b|\bback[ -]?up\b",
    "kitchen": r"\bkitchen",
    "parking": r"\bparking\b",
    "security": r"\bsecurity\b|\bguards?\b|\bcctv\b",
}
# "No parking" and "un-furnished" say the opposite.
_NOT_NEGATED = r"^(?!.*\b(no|not|non|un|without)\b)"


def amenity_query(amenity: AmenityFilter) -> dict:
    """Matches listings where at least one amenity means this."""
    return {"amenities": {"$regex": f"{_NOT_NEGATED}.*({_PATTERNS[amenity]})", "$options": "i"}}
