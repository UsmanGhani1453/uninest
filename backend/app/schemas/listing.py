import re
from typing import Annotated, Literal

from pydantic import AfterValidator, BaseModel, ConfigDict, Field, model_validator

from app.models.listing import MapPin


AccommodationType = Literal["hostel", "apartment", "room"]

_UPLOADED_IMAGE = re.compile(r"/uploads/([0-9a-f]{32}|demo-[a-z-]+)\.(jpg|png|webp)")


def _check_image_url(value: str) -> str:
    value = value.strip()
    if _UPLOADED_IMAGE.fullmatch(value) or re.fullmatch(r"https?://[^\s\"'<>]+", value):
        return value
    raise ValueError("Image URLs must be uploaded images or http(s) links")


ImageUrl = Annotated[str, Field(max_length=2000), AfterValidator(_check_image_url)]


class ListingRoomInput(BaseModel):
    id: str | None = None
    name: str = Field(min_length=1, max_length=80)
    seat_count: int = Field(ge=1, le=100)


class ListingCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    title: str = Field(min_length=5, max_length=140)
    description: str = Field(min_length=20, max_length=5000)
    accommodation_type: AccommodationType = "hostel"
    rent_per_month: float = Field(gt=0)
    security_deposit: float = Field(default=0, ge=0)
    address: str = Field(min_length=5, max_length=500)
    area: str = Field(min_length=2, max_length=100)
    city: str = "Lahore"
    rooms: list[ListingRoomInput] = Field(min_length=1, max_length=100)
    university_names: list[str] = Field(default_factory=list)
    amenities: list[str] = Field(default_factory=list)
    image_urls: list[ImageUrl] = Field(default_factory=list, max_length=20)
    bathrooms: int = Field(default=1, ge=1)
    pin: MapPin | None = None


class ListingUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    title: str | None = Field(default=None, min_length=5, max_length=140)
    description: str | None = Field(default=None, min_length=20, max_length=5000)
    accommodation_type: AccommodationType | None = None
    rent_per_month: float | None = Field(default=None, gt=0)
    security_deposit: float | None = Field(default=None, ge=0)
    address: str | None = Field(default=None, min_length=5, max_length=500)
    area: str | None = Field(default=None, min_length=2, max_length=100)
    city: str | None = None
    rooms: list[ListingRoomInput] | None = Field(default=None, min_length=1, max_length=100)
    university_names: list[str] | None = None
    amenities: list[str] | None = None
    image_urls: list[ImageUrl] | None = Field(default=None, max_length=20)
    bathrooms: int | None = Field(default=None, ge=1)
    # Send null to remove the pin.
    pin: MapPin | None = None
    is_available: bool | None = None

    @model_validator(mode="after")
    def fields_sent_must_have_values(self):
        # Leaving a field out keeps it; sending null would save an empty value the listing can't hold.
        empty = sorted(name for name in self.model_fields_set - {"pin"} if getattr(self, name) is None)
        if empty:
            raise ValueError(f"These fields cannot be empty: {', '.join(empty)}.")
        return self

    @model_validator(mode="after")
    def room_ids_must_be_unique(self):
        if self.rooms is not None:
            room_ids = [room.id for room in self.rooms if room.id is not None]
            if len(room_ids) != len(set(room_ids)):
                raise ValueError("Room IDs must be unique.")
        return self


class NearbyPlace(BaseModel):
    name: str | None = None
    m: int


class ListingLocation(BaseModel):
    lat: float
    lng: float
    # False when the owner pinned the building; True when it's the centre of the listing's area.
    approximate: bool = True


class ListingResponse(BaseModel):
    id: str
    title: str
    description: str
    accommodation_type: str
    rent_per_month: float
    security_deposit: float
    address: str
    area: str
    city: str
    university_names: list[str]
    amenities: list[str]
    image_urls: list[str]
    bedrooms: int
    bathrooms: int
    capacity: int
    rooms: list[ListingRoomInput] = Field(default_factory=list)
    pin: MapPin | None = None
    owner_id: str
    is_verified: bool
    is_available: bool
    is_rejected: bool = False
    # An example, not a real place: it can't be requested, messaged about or saved.
    is_sample: bool = False
    verification_note: str | None = None
    reviewed_at: str | None = None
    location: ListingLocation | None = None
    nearby: dict[str, NearbyPlace] = Field(default_factory=dict)
    # Average star rating from students' reviews; None until the first review.
    rating: float | None = None
    review_count: int = 0
    # Straight-line metres from the campus in a "near" search; None in other responses.
    distance_m: int | None = None
