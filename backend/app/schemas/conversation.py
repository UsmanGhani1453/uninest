from typing import Annotated

from pydantic import BaseModel, StringConstraints, model_validator

from app.models.safety import ReportReason

MessageText = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=2000)]


class MessageCreate(BaseModel):
    text: MessageText


class ReportCreate(BaseModel):
    reason: ReportReason
    details: Annotated[str, StringConstraints(strip_whitespace=True, max_length=1000)] = ""


class ConversationStart(MessageCreate):
    """A student names a listing; either side of a booking can name the booking instead."""

    listing_id: str | None = None
    booking_id: str | None = None

    @model_validator(mode="after")
    def one_target(self):
        if (self.listing_id is None) == (self.booking_id is None):
            raise ValueError("Give either a listing or a booking.")
        return self
