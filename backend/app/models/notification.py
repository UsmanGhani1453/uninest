from datetime import datetime, timezone
from typing import Literal

from beanie import Document
from pydantic import Field
from pymongo import ASCENDING, DESCENDING, IndexModel


class Notification(Document):
    recipient_id: str
    event_type: Literal[
        "booking_requested",
        "booking_approved",
        "booking_rejected",
        "booking_cancelled",
        "booking_expired",
        "listing_approved",
        "listing_rejected",
        "conversation_reported",
        "payment_recorded",
        "payment_removed",
        "payment_questioned",
        "payment_online",
    ]
    title: str
    message: str
    booking_id: str | None = None  # None for news about a listing itself
    listing_id: str
    is_read: bool = False
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    read_at: datetime | None = None

    class Settings:
        name = "notifications"
        indexes = [
            IndexModel([("recipient_id", ASCENDING), ("created_at", DESCENDING)]),
            IndexModel([("recipient_id", ASCENDING), ("is_read", ASCENDING)]),
        ]
