from datetime import datetime, timezone

from beanie import Document
from pydantic import Field
from pymongo import ASCENDING, IndexModel


class StoredImage(Document):
    """An uploaded photo. Kept in the database because a free server's own files don't last."""

    id: str  # the file name in its URL, e.g. "<name>.jpg" for "/uploads/<name>.jpg"
    content_type: str
    content: bytes
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))

    class Settings:
        name = "images"
        indexes = [IndexModel([("created_at", ASCENDING)])]
