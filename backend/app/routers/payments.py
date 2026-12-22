"""Owners record what students paid them directly. No money passes through UniNest."""

from datetime import datetime, timedelta, timezone

from beanie import PydanticObjectId
from fastapi import APIRouter, Depends, HTTPException
from pymongo.errors import DuplicateKeyError

from app.core.dependencies import require_roles
from app.models.booking import Booking
from app.models.listing import Listing
from app.models.notification import Notification
from app.models.payment import Payment
from app.models.user import User
from app.routers.bookings import admin_user_ids
from app.schemas.payment import PaymentCreate, PaymentQuestion
from app.services.payments import payment_dict

router = APIRouter(prefix="/bookings/{booking_id}/payments", tags=["payments"])

PAKISTAN = timezone(timedelta(hours=5))
# Catches a mistyped year.
OLDEST = timedelta(days=365)
MAX_PER_BOOKING = 100


async def _booking(booking_id: str, user: User) -> Booking:
    item = await Booking.get(booking_id) if PydanticObjectId.is_valid(booking_id) else None
    if not item or str(user.id) != (item.owner_id if user.role == "owner" else item.student_id):
        raise HTTPException(status_code=404, detail="Booking not found")
    return item


async def _payment(booking: Booking, payment_id: str) -> Payment:
    item = await Payment.get(payment_id) if PydanticObjectId.is_valid(payment_id) else None
    if not item or item.booking_id != str(booking.id):
        raise HTTPException(status_code=404, detail="Payment not found")
    if item.is_removed:
        raise HTTPException(status_code=409, detail="This payment was already removed.")
    return item


async def _change(payment: Payment, changes: dict) -> None:
    """Change a payment unless it was removed in the meantime."""
    result = await Payment.get_pymongo_collection().update_one(
        {"_id": payment.id, "is_removed": False}, {"$set": changes}
    )
    if result.matched_count == 0:
        raise HTTPException(status_code=409, detail="This payment was already removed.")


async def _place(booking: Booking) -> str:
    listing = await Listing.get(booking.listing_id) if PydanticObjectId.is_valid(booking.listing_id) else None
    return listing.title if listing else "the property"


async def _notify(recipients: list[str], event_type: str, title: str, message: str, booking: Booking) -> None:
    for recipient_id in recipients:
        await Notification(
            recipient_id=recipient_id, event_type=event_type, title=title,
            message=message, booking_id=str(booking.id), listing_id=booking.listing_id,
        ).insert()


def _amount(payment: Payment) -> str:
    return f"{payment.kind} payment of Rs {payment.amount:,}"


@router.post("", status_code=201)
async def record_payment(booking_id: str, payload: PaymentCreate, user: User = Depends(require_roles("owner"))) -> dict:
    booking = await _booking(booking_id, user)
    if booking.status != "approved":
        raise HTTPException(status_code=409, detail="Payments can be recorded only for an approved booking.")
    today = datetime.now(PAKISTAN).date()
    if payload.paid_on > today:
        raise HTTPException(status_code=422, detail="The payment date can't be in the future.")
    if payload.paid_on < booking.created_at.date() - OLDEST:
        raise HTTPException(status_code=422, detail="Check the year of the payment date.")
    if await Payment.find(Payment.booking_id == booking_id).count() >= MAX_PER_BOOKING:
        raise HTTPException(status_code=409, detail="This booking has too many payment records.")
    payment = Payment(booking_id=booking_id, **payload.model_dump())
    try:
        await payment.insert()
    except DuplicateKeyError as error:
        raise HTTPException(status_code=409, detail="You already recorded this payment. For two equal payments on one day, record the total instead.") from error
    await _notify(
        [booking.student_id], "payment_recorded", "Payment recorded",
        f"The owner of {await _place(booking)} recorded your {_amount(payment)}. If that's wrong, say so in My bookings.", booking,
    )
    return payment_dict(payment)


@router.delete("/{payment_id}", status_code=204)
async def remove_payment(booking_id: str, payment_id: str, user: User = Depends(require_roles("owner"))) -> None:
    """Mark a mistaken record as removed. It stays visible, but no longer counts."""
    booking = await _booking(booking_id, user)
    payment = await _payment(booking, payment_id)
    await _change(payment, {"is_removed": True})
    await _notify(
        [booking.student_id], "payment_removed", "Payment record removed",
        f"The owner of {await _place(booking)} removed the record of your {_amount(payment)}.", booking,
    )


@router.put("/{payment_id}/question", status_code=204)
async def question_payment(
    booking_id: str, payment_id: str, payload: PaymentQuestion, user: User = Depends(require_roles("student"))
) -> None:
    """The student says a record is wrong. The owner and the admins are told."""
    booking = await _booking(booking_id, user)
    payment = await _payment(booking, payment_id)
    await _change(payment, {"question": payload.reason})
    if payment.question is None:  # changing the reason doesn't notify everyone again
        await _notify(
            [booking.owner_id, *await admin_user_ids(None)], "payment_questioned", "Payment questioned",
            f"The student says the {_amount(payment)} at {await _place(booking)} is wrong: {payload.reason}",
            booking,
        )


@router.delete("/{payment_id}/question", status_code=204)
async def withdraw_question(booking_id: str, payment_id: str, user: User = Depends(require_roles("student"))) -> None:
    booking = await _booking(booking_id, user)
    await _change(await _payment(booking, payment_id), {"question": None})
