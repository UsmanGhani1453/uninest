from datetime import datetime, timedelta, timezone

from beanie import Document, Indexed
from pydantic import Field
from pymongo import ASCENDING, IndexModel

CONFIRMATION_LINK_LIFETIME = timedelta(days=1)


class EmailConfirmation(Document):
    """A link that was emailed to prove an address belongs to the account. Only the token's hash is kept."""

    user_id: str
    token_hash: Indexed(str, unique=True)
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))

    class Settings:
        name = "email_confirmations"
        indexes = [
            IndexModel([("user_id", ASCENDING)]),
            IndexModel(
                [("created_at", ASCENDING)], expireAfterSeconds=int(CONFIRMATION_LINK_LIFETIME.total_seconds())
            ),
        ]
