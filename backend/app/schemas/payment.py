from datetime import date
from typing import Annotated

from pydantic import BaseModel, Field, StringConstraints

from app.models.payment import PaymentKind, PaymentMethod


class PaymentCreate(BaseModel):
    kind: PaymentKind
    amount: int = Field(gt=0, le=10_000_000)
    paid_on: date
    method: PaymentMethod


class PaymentQuestion(BaseModel):
    reason: Annotated[str, StringConstraints(strip_whitespace=True, min_length=5, max_length=500)]
