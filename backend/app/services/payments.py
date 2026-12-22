from typing import Iterable

from app.models.booking import Booking
from app.models.payment import Payment


async def payments_by_booking(booking_ids: Iterable[str]) -> dict[str, list[Payment]]:
    found: dict[str, list[Payment]] = {}
    payments = await Payment.find({"booking_id": {"$in": list(booking_ids)}}).sort(
        [("paid_on", 1), ("created_at", 1)]
    ).to_list()
    for payment in payments:
        found.setdefault(payment.booking_id, []).append(payment)
    return found


def payment_dict(payment: Payment) -> dict:
    return {
        "id": str(payment.id),
        "kind": payment.kind,
        "amount": payment.amount,
        "paid_on": payment.paid_on,
        "method": payment.method,
        "question": payment.question,
        "is_removed": payment.is_removed,
    }


def commission_is_due(booking: Booking, payments: Iterable[Payment]) -> bool:
    """Commission is a share of one month's rent, so it counts once that much rent has been received.

    Records the student questions don't count until that is settled.
    """
    received = sum(
        item.amount for item in payments if item.kind == "rent" and not item.is_removed and item.question is None
    )
    return received > 0 and received >= booking.monthly_rent_snapshot
