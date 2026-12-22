from datetime import datetime, timezone

from beanie import Document
from pydantic import Field
from pymongo import ASCENDING, DESCENDING, IndexModel


class SavedPlace(Document):
    """A listing a student marked to come back to."""

    student_id: str
    listing_id: str
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))

    class Settings:
        name = "saved_places"
        indexes = [
            IndexModel([("student_id", ASCENDING), ("listing_id", ASCENDING)], unique=True, name="saved_once"),
            IndexModel([("student_id", ASCENDING), ("created_at", DESCENDING)]),
            IndexModel([("listing_id", ASCENDING)]),
        ]
