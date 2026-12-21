from typing import Annotated

from pydantic import BaseModel, Field, StringConstraints


class ReviewCreate(BaseModel):
    booking_id: str
    rating: int = Field(ge=1, le=5)
    comment: Annotated[str, StringConstraints(strip_whitespace=True, min_length=3, max_length=1500)]
