from datetime import datetime, timezone
from typing import Literal
from uuid import uuid4

from beanie import Document
from pydantic import BaseModel, Field
from pymongo import ASCENDING, DESCENDING, IndexModel


class ListingRoom(BaseModel):
    id: str = Field(default_factory=lambda: uuid4().hex)
    name: str = Field(min_length=1, max_length=80)
    seat_count: int = Field(ge=1, le=100)


# Roughly Lahore and its edges; a pin outside this is almost certainly a mistake.
LAHORE_BOUNDS = {"lat": (31.2, 31.75), "lng": (73.95, 74.6)}


class MapPin(BaseModel):
    lat: float = Field(ge=LAHORE_BOUNDS["lat"][0], le=LAHORE_BOUNDS["lat"][1])
    lng: float = Field(ge=LAHORE_BOUNDS["lng"][0], le=LAHORE_BOUNDS["lng"][1])


class Listing(Document):
    title: str = Field(min_length=5, max_length=140)
    description: str = Field(min_length=20, max_length=5000)
    accommodation_type: Literal["hostel", "apartment", "room"] = "hostel"
    rent_per_month: float = Field(gt=0)
    security_deposit: float = Field(default=0, ge=0)
    address: str
    area: str
    city: str = "Lahore"
    university_names: list[str] = Field(default_factory=list)
    amenities: list[str] = Field(default_factory=list)
    image_urls: list[str] = Field(default_factory=list)
    bedrooms: int = Field(default=1, ge=1)
    bathrooms: int = Field(default=1, ge=1)
    capacity: int = Field(default=1, ge=1)
    rooms: list[ListingRoom] = Field(default_factory=list)
    # The building's exact spot, if the owner pinned it; otherwise maps use the area's centre.
    pin: MapPin | None = None
    availability_version: int = 0
    owner_id: str
    is_verified: bool = False
    is_rejected: bool = False
    verification_note: str | None = None
    reviewed_by: str | None = None
    reviewed_at: datetime | None = None
    is_available: bool = True
    # True for an example that isn't a real place. Never False: in sorting, None and a missing value are equal.
    is_sample: Literal[True] | None = None
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))

    @property
    def is_public(self) -> bool:
        """Whether students can find and open it."""
        return self.is_verified and not self.is_rejected and self.is_available and bool(self.rooms)

    class Settings:
        name = "listings"
        indexes = [
            IndexModel([("owner_id", ASCENDING), ("created_at", DESCENDING)]),
            IndexModel([
                ("is_verified", ASCENDING),
                ("is_available", ASCENDING),
                ("created_at", DESCENDING),
            ]),
        ]
