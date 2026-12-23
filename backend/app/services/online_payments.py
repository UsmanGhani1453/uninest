import logging
from datetime import datetime, timedelta, timezone

from beanie import PydanticObjectId

from app.models.booking import Booking
from app.models.listing import Listing
from app.models.notification import Notification
from app.models.online_checkout import OnlineCheckout
from app.services import safepay

logger = logging.getLogger(__name__)

# A payment page works for an hour, so nothing older than this can still be paid.
STILL_OPEN = timedelta(days=2)


async def open_checkouts(**filters: str) -> list[OnlineCheckout]:
    return await OnlineCheckout.find(
        {**filters, "paid_at": None, "created_at": {"$gt": datetime.now(timezone.utc) - STILL_OPEN}}
    ).sort([("created_at", -1)]).to_list()


async def settle(checkout: OnlineCheckout) -> str:
    """Ask Safepay about a payment, and count it once if it went through. Returns its state."""
    state = await safepay.tracker_state(checkout.tracker, checkout.amount)
    if state != safepay.PAID:
        return state
    result = await OnlineCheckout.get_pymongo_collection().update_one(
        {"_id": checkout.id, "paid_at": None}, {"$set": {"paid_at": datetime.now(timezone.utc)}}
    )
    if result.modified_count:  # not when another check was quicker
        await _tell_both(checkout)
    return state


async def _tell_both(checkout: OnlineCheckout) -> None:
    booking = await Booking.get(checkout.booking_id)
    if booking is None:
        return
    listing = await Listing.get(booking.listing_id) if PydanticObjectId.is_valid(booking.listing_id) else None
    place = listing.title if listing else "the property"
    paid = f"deposit of Rs {checkout.amount:,} for {place} was paid online"
    for recipient_id, message in (
        (booking.student_id, f"Your {paid}."), (booking.owner_id, f"The {paid} by the student."),
    ):
        await Notification(
            recipient_id=recipient_id, event_type="payment_online", title="Deposit paid online",
            message=message, booking_id=checkout.booking_id, listing_id=booking.listing_id,
        ).insert()


async def settle_open_checkouts() -> None:
    """Find payments whose student closed the page before coming back to UniNest."""
    if not safepay.is_on():
        return
    for checkout in await open_checkouts():
        try:
            await settle(checkout)
        except safepay.SafepayError as error:
            logger.warning("Could not check an online payment: %s", error)
