from datetime import datetime, timedelta, timezone

from beanie import Document, Indexed
from pydantic import Field
from pymongo import ASCENDING, IndexModel

RESET_LINK_LIFETIME = timedelta(hours=1)


class PasswordReset(Document):
    """A reset link that was emailed. Only the token's hash is kept, so the database can't open one."""

    user_id: str
    token_hash: Indexed(str, unique=True)
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))

    class Settings:
        name = "password_resets"
        indexes = [
            IndexModel([("user_id", ASCENDING)]),
            # MongoDB clears out old links itself, up to a minute or so after they expire.
            IndexModel([("created_at", ASCENDING)], expireAfterSeconds=int(RESET_LINK_LIFETIME.total_seconds())),
        ]
