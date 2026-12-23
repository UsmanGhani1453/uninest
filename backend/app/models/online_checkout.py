from datetime import datetime, timezone

from beanie import Document
from pydantic import Field
from pymongo import ASCENDING, IndexModel


class OnlineCheckout(Document):
    """A deposit a student started paying online. It counts as a payment once paid_at is set.

    Kept apart from Payment, so an owner can't record, change or remove an online payment.
    """

    tracker: str  # Safepay's name for this payment
    booking_id: str
    student_id: str
    amount: int = Field(gt=0)  # whole rupees
    paid_at: datetime | None = None
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))

    class Settings:
        name = "online_checkouts"
        indexes = [
            IndexModel([("tracker", ASCENDING)], unique=True),
            IndexModel([("booking_id", ASCENDING)]),
            IndexModel([("paid_at", ASCENDING), ("created_at", ASCENDING)]),
        ]
