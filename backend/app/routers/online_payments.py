"""Students pay their deposit on Safepay's page. Test mode only: see services/safepay.py."""

import logging

from beanie import PydanticObjectId
from fastapi import APIRouter, Depends, HTTPException

from app.core.dependencies import require_roles
from app.models.booking import Booking
from app.models.online_checkout import OnlineCheckout
from app.models.user import User
from app.services import safepay
from app.services.attempts import Limit, count_attempt
from app.services.online_payments import open_checkouts, settle
from app.services.payments import deposit_is_recorded, payments_by_booking

logger = logging.getLogger(__name__)
router = APIRouter(tags=["online payments"])


def _unavailable(error: safepay.SafepayError) -> HTTPException:
    logger.warning("Online payment failed: %s", error)
    return HTTPException(status_code=502, detail="Safepay isn't answering right now. Please try again in a few minutes.")


async def _refuse_if_paid(booking_id: str) -> None:
    payments = (await payments_by_booking([booking_id])).get(booking_id, [])
    if deposit_is_recorded(payments):
        raise HTTPException(status_code=409, detail="The deposit for this booking is already paid.")


@router.post("/bookings/{booking_id}/online-deposit")
async def start_online_deposit(booking_id: str, user: User = Depends(require_roles("student"))) -> dict:
    """Return the address of Safepay's payment page for this booking's deposit."""
    if not safepay.is_on():
        raise HTTPException(status_code=404, detail="Online payment isn't available.")
    booking = await Booking.get(booking_id) if PydanticObjectId.is_valid(booking_id) else None
    if not booking or booking.student_id != str(user.id):
        raise HTTPException(status_code=404, detail="Booking not found")
    amount = round(booking.security_deposit_snapshot)
    if booking.status != "approved" or amount <= 0:
        raise HTTPException(status_code=409, detail="Only the deposit of an approved booking can be paid online.")
    await _refuse_if_paid(booking_id)
    await count_attempt(Limit("online-payment", str(user.id), 20, 60))
    try:
        tracker = None
        # An earlier try may have gone through, or may still be waiting to be paid.
        for checkout in await open_checkouts(booking_id=booking_id):
            if await settle(checkout) == safepay.STARTED and checkout.amount == amount:
                tracker = tracker or checkout.tracker
        await _refuse_if_paid(booking_id)
        if tracker is None:
            tracker = await safepay.create_tracker(amount, booking_id)
            await OnlineCheckout(
                tracker=tracker, booking_id=booking_id, student_id=str(user.id), amount=amount
            ).insert()
        return {"url": await safepay.checkout_url(tracker)}
    except safepay.SafepayError as error:
        raise _unavailable(error) from error


@router.post("/online-payments/{tracker}/check")
async def check_online_payment(tracker: str, user: User = Depends(require_roles("student"))) -> dict:
    """Called when a student comes back from Safepay. Only Safepay's own answer counts."""
    checkout = await OnlineCheckout.find_one(
        OnlineCheckout.tracker == tracker, OnlineCheckout.student_id == str(user.id)
    )
    if not safepay.is_on() or checkout is None:
        raise HTTPException(status_code=404, detail="Payment not found")
    if checkout.paid_at:
        return {"paid": True}
    await count_attempt(Limit("online-check", str(user.id), 60, 60))
    try:
        return {"paid": await settle(checkout) == safepay.PAID}
    except safepay.SafepayError as error:
        raise _unavailable(error) from error
