from datetime import datetime

from beanie import Document
from pymongo import ASCENDING, IndexModel


class AttemptCount(Document):
    """How often something was tried in one period, for example signing in to one account."""

    id: str
    tries: int = 0
    expires_at: datetime

    class Settings:
        name = "attempt_counts"
        # MongoDB clears out old counts itself.
        indexes = [IndexModel([("expires_at", ASCENDING)], expireAfterSeconds=0)]
