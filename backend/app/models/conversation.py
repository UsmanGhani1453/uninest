from datetime import datetime, timezone

from beanie import Document
from pydantic import Field
from pymongo import ASCENDING, DESCENDING, IndexModel


class Conversation(Document):
    """Messages between one student and one listing's owner."""

    listing_id: str
    student_id: str
    owner_id: str
    # Kept here so the conversation still makes sense after the listing is deleted.
    listing_title: str
    # Null until the first message is saved.
    last_message_at: datetime | None = None
    last_message_text: str = ""
    last_sender_id: str | None = None
    student_unread: int = 0
    owner_unread: int = 0
    # When each of them last had the conversation open.
    student_seen_at: datetime | None = None
    owner_seen_at: datetime | None = None
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))

    class Settings:
        name = "conversations"
        indexes = [
            IndexModel([("listing_id", ASCENDING), ("student_id", ASCENDING)], unique=True, name="one_per_student_listing"),
            IndexModel([("student_id", ASCENDING), ("last_message_at", DESCENDING)]),
            IndexModel([("owner_id", ASCENDING), ("last_message_at", DESCENDING)]),
        ]


class Message(Document):
    conversation_id: str
    sender_id: str
    text: str = Field(min_length=1, max_length=2000)
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))

    class Settings:
        name = "messages"
        indexes = [IndexModel([("conversation_id", ASCENDING), ("created_at", DESCENDING)])]
