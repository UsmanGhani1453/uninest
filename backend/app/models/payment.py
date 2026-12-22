from datetime import date, datetime, timezone
from typing import Literal

from beanie import Document
from pydantic import Field
from pymongo import ASCENDING, IndexModel

PaymentKind = Literal["deposit", "rent"]
PaymentMethod = Literal["cash", "bank", "jazzcash", "easypaisa", "other"]


class Payment(Document):
    """Money an owner says a student paid them directly. UniNest never handles the money itself.

    A removed record is kept and stays visible to both sides, so the history can't be quietly changed.
    """

    booking_id: str
    kind: PaymentKind
    amount: int = Field(gt=0)  # whole rupees
    paid_on: date
    method: PaymentMethod
    # The student says this record is wrong, and why.
    question: str | None = None
    is_removed: bool = False
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))

    class Settings:
        name = "payments"
        indexes = [
            IndexModel([("booking_id", ASCENDING), ("paid_on", ASCENDING)]),
            # So that a double click or a retry doesn't record the same payment twice.
            IndexModel(
                [("booking_id", ASCENDING), ("kind", ASCENDING), ("amount", ASCENDING), ("paid_on", ASCENDING)],
                unique=True,
                partialFilterExpression={"is_removed": False},
                name="recorded_once",
            ),
        ]
