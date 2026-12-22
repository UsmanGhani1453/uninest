"""Emails to owners about booking requests waiting for their answer."""

import logging
from datetime import datetime, timedelta, timezone
from html import escape

from beanie import PydanticObjectId

from app.core.config import settings
from app.models.booking import Booking
from app.models.listing import Listing
from app.models.user import User
from app.services.email import send_email

logger = logging.getLogger("uvicorn.error")

# Pakistan has no daylight saving, so a fixed offset is right all year.
LAHORE_TIME = timezone(timedelta(hours=5))


def request_expires_at(booking: Booking) -> datetime:
    return booking.created_at + timedelta(days=settings.BOOKING_REQUEST_DAYS)


def _local_time(value: datetime) -> str:
    """"29 December at 1:19 pm", Lahore time."""
    value = value.astimezone(LAHORE_TIME)
    return f"{value.day} {value:%B} at {value.hour % 12 or 12}:{value:%M} {'am' if value.hour < 12 else 'pm'}"


async def _email_owner(booking: Booking, subject: str, opening: str) -> None:
    """`subject` and `opening` may use {place} and {student}."""
    owner = await User.get(PydanticObjectId(booking.owner_id))
    if not owner or not owner.is_active:
        return
    listing = await Listing.get(PydanticObjectId(booking.listing_id))
    student = await User.get(PydanticObjectId(booking.student_id))
    names = {
        # One line only: a line break isn't allowed in an email's subject.
        "place": " ".join(listing.title.split()) if listing else "your property",
        "student": " ".join(student.full_name.split()) if student else "A student",
    }
    opening = opening.format(**names)
    move_in = f"{booking.move_in_date.day} {booking.move_in_date:%B %Y}"
    stay = "1 month" if booking.duration_months == 1 else f"{booking.duration_months} months"
    closes = f"Please answer by {_local_time(request_expires_at(booking))}. After that, the request closes by itself."
    link = f"{settings.frontend_url}/owner"
    message = (booking.student_message or "").strip()

    text = [f"Hi {owner.full_name},", opening, f"Move-in: {move_in}\nStay: {stay}"]
    html = [
        f"<p>Hi {escape(owner.full_name)},</p>",
        f"<p>{escape(opening)}</p>",
        f"<p>Move-in: <strong>{move_in}</strong><br>Stay: <strong>{stay}</strong></p>",
    ]
    if message:
        text.append(f"Their message:\n{message}")
        html.append(f'<p>Their message:</p><blockquote style="white-space:pre-wrap">{escape(message)}</blockquote>')
    text += [closes, f"Approve or reject it on your dashboard:\n{link}"]
    html += [f"<p>{closes}</p>", f'<p><a href="{escape(link)}">Approve or reject it on your dashboard</a></p>']
    await send_email(owner.email, subject.format(**names), "\n\n".join(text) + "\n", "".join(html))


async def email_new_request(booking: Booking) -> None:
    """Tell the owner about a new request. The request itself is already saved, so this never raises."""
    try:
        # Asking, cancelling and asking again shouldn't fill the owner's inbox.
        asked_before = await Booking.find_one(
            Booking.listing_id == booking.listing_id,
            Booking.student_id == booking.student_id,
            {"_id": {"$ne": booking.id}},
            Booking.created_at > booking.created_at - timedelta(days=1),
        )
        if not asked_before:
            await _email_owner(
                booking, "New booking request for {place}", "{student} would like a seat at {place}."
            )
    except Exception:
        logger.exception("Could not email the owner about booking request %s", booking.id)


async def email_reminder(booking: Booking) -> None:
    """Remind the owner that a request is about to close. Raises if the email can't be sent."""
    await _email_owner(
        booking, "Closing soon: booking request for {place}", "{student} is still waiting for your answer about {place}."
    )
