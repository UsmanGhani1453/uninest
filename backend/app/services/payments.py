from datetime import date, timedelta, timezone
from typing import Iterable, NamedTuple

from app.models.booking import Booking
from app.models.online_checkout import OnlineCheckout
from app.models.payment import Payment

PAKISTAN = timezone(timedelta(hours=5))


class OnlinePayment(NamedTuple):
    """A deposit paid online, in the shape of a Payment. Nobody can remove or question it."""

    id: str
    amount: int
    paid_on: date
    kind: str = "deposit"
    method: str = "online"
    question: None = None
    is_removed: bool = False


AnyPayment = Payment | OnlinePayment


async def payments_by_booking(booking_ids: Iterable[str]) -> dict[str, list[AnyPayment]]:
    ids = list(booking_ids)
    found: dict[str, list[AnyPayment]] = {}
    online = await OnlineCheckout.find({"booking_id": {"$in": ids}, "paid_at": {"$ne": None}}).sort("paid_at").to_list()
    for item in online:
        found.setdefault(item.booking_id, []).append(
            OnlinePayment(str(item.id), item.amount, item.paid_at.astimezone(PAKISTAN).date())
        )
    payments = await Payment.find({"booking_id": {"$in": ids}}).sort(
        [("paid_on", 1), ("created_at", 1)]
    ).to_list()
    for payment in payments:
        found.setdefault(payment.booking_id, []).append(payment)
    return found


def deposit_is_recorded(payments: Iterable[AnyPayment]) -> bool:
    return any(item.kind == "deposit" and not item.is_removed for item in payments)


def payment_dict(payment: AnyPayment) -> dict:
    return {
        "id": str(payment.id),
        "kind": payment.kind,
        "amount": payment.amount,
        "paid_on": payment.paid_on,
        "method": payment.method,
        "question": payment.question,
        "is_removed": payment.is_removed,
    }


def commission_is_due(booking: Booking, payments: Iterable[AnyPayment]) -> bool:
    """Commission is a share of one month's rent, so it counts once that much rent has been received.

    Records the student questions don't count until that is settled.
    """
    received = sum(
        item.amount for item in payments if item.kind == "rent" and not item.is_removed and item.question is None
    )
    return received > 0 and received >= booking.monthly_rent_snapshot
