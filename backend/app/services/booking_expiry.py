"""Follows up on booking requests an owner hasn't answered: a reminder a day before the deadline, then closing."""

import asyncio
import logging
from datetime import datetime, timedelta, timezone

from beanie import PydanticObjectId
from pymongo import AsyncMongoClient

from app.core.config import settings
from app.models.booking import Booking
from app.models.listing import Listing
from app.models.notification import Notification
from app.services.booking_emails import email_reminder, email_student_update
from app.services.online_payments import settle_open_checkouts
from app.services.uploads import delete_abandoned_uploads

logger = logging.getLogger("uvicorn.error")

CHECK_EVERY = timedelta(minutes=10)
REMIND_BEFORE = timedelta(days=1)


async def remind_owners() -> int:
    """Email owners once about each request that closes within a day. Returns how many were sent."""
    limit = timedelta(days=settings.BOOKING_REQUEST_DAYS)
    if limit <= REMIND_BEFORE:
        return 0  # the email about the new request has only just gone out
    now = datetime.now(timezone.utc)
    due = await Booking.find(
        Booking.status == "pending",
        Booking.reminder_sent_at == None,  # noqa: E711 - a database query, not a Python comparison
        Booking.created_at <= now - limit + REMIND_BEFORE,
        Booking.created_at > now - limit,
    ).to_list()
    sent = 0
    bookings = Booking.get_pymongo_collection()
    for booking in due:
        # Marked first, so that two servers checking at once can't both send it.
        marked = await bookings.update_one(
            {"_id": booking.id, "status": "pending", "reminder_sent_at": None}, {"$set": {"reminder_sent_at": now}}
        )
        if marked.modified_count == 0:
            continue
        try:
            await email_reminder(booking)
            sent += 1
        except Exception:
            logger.warning("Could not send a reminder for booking request %s; will retry", booking.id, exc_info=True)
            await bookings.update_one({"_id": booking.id}, {"$set": {"reminder_sent_at": None}})
    return sent


async def close_unanswered_requests(client: AsyncMongoClient) -> int:
    """Close every overdue request and tell the student and owner. Returns how many were closed."""
    deadline = datetime.now(timezone.utc) - timedelta(days=settings.BOOKING_REQUEST_DAYS)
    overdue = await Booking.find(Booking.status == "pending", Booking.created_at <= deadline).to_list()
    closed = 0
    for booking in overdue:
        try:
            was_closed = await _close(client, booking)
        except Exception:
            # For example, the owner answered at this very moment. One request mustn't hold up the
            # others, and the next check tries again.
            logger.warning("Could not close booking request %s; will retry", booking.id, exc_info=True)
            continue
        if was_closed:
            closed += 1
            booking.status = "expired"
            await email_student_update(booking)
    return closed


async def _close(client: AsyncMongoClient, booking: Booking) -> bool:
    days = settings.BOOKING_REQUEST_DAYS
    period = "1 day" if days == 1 else f"{days} days"
    async with client.start_session() as session:
        async with await session.start_transaction():
            # Only if it's still pending: it may have been answered, or closed by another server.
            result = await Booking.get_pymongo_collection().update_one(
                {"_id": booking.id, "status": "pending"},
                {"$set": {
                    "status": "expired",
                    "resolution_note": f"Closed because the owner didn't answer within {period}.",
                }},
                session=session,
            )
            if result.modified_count == 0:
                return False
            listing = await Listing.get(PydanticObjectId(booking.listing_id), session=session)
            place = listing.title if listing else "the property"
            messages = {
                booking.student_id: (
                    f"The owner didn't answer your request at {place} within {period}, so it was closed. "
                    "You can ask again or choose another place."
                ),
                booking.owner_id: (
                    f"You didn't answer a booking request at {place} within {period}, so it was closed. "
                    "The student can ask again."
                ),
            }
            for recipient_id, message in messages.items():
                await Notification(
                    recipient_id=recipient_id,
                    event_type="booking_expired",
                    title="Booking request closed",
                    message=message,
                    booking_id=str(booking.id),
                    listing_id=booking.listing_id,
                ).insert(session=session)
    return True


async def check_once(client: AsyncMongoClient) -> None:
    closed = await close_unanswered_requests(client)
    if closed:
        logger.info("Closed %d unanswered booking request(s)", closed)
    await remind_owners()
    await delete_abandoned_uploads()
    await settle_open_checkouts()


async def follow_up_requests(client: AsyncMongoClient) -> None:
    """Check now and then every few minutes, for as long as the app runs."""
    while True:
        try:
            await check_once(client)
        except Exception:
            # Whatever went wrong, one bad check mustn't end the checks for good.
            logger.exception("Could not finish the regular checks")
        await asyncio.sleep(CHECK_EVERY.total_seconds())
