"""Emails between owners and students: booking requests, their outcome, and new messages."""

import logging
from datetime import datetime, timedelta, timezone
from html import escape

from beanie import PydanticObjectId

from app.core.config import settings
from app.models.booking import Booking
from app.models.conversation import Conversation, Message
from app.models.listing import Listing
from app.models.user import User
from app.services.email import send_email
from app.services.ratings import reviewer_name

logger = logging.getLogger("uvicorn.error")

# Pakistan has no daylight saving, so a fixed offset is right all year.
LAHORE_TIME = timezone(timedelta(hours=5))


def request_expires_at(booking: Booking) -> datetime:
    return booking.created_at + timedelta(days=settings.BOOKING_REQUEST_DAYS)


def _local_time(value: datetime) -> str:
    """"29 December at 1:19 pm", Lahore time."""
    value = value.astimezone(LAHORE_TIME)
    return f"{value.day} {value:%B} at {value.hour % 12 or 12}:{value:%M} {'am' if value.hour < 12 else 'pm'}"


def _one_line(value: str) -> str:
    """A line break isn't allowed in an email's subject."""
    return " ".join(value.split())


def _stay_details(booking: Booking) -> str:
    move_in = f"{booking.move_in_date.day} {booking.move_in_date:%B %Y}"
    stay = "1 month" if booking.duration_months == 1 else f"{booking.duration_months} months"
    return f"Move-in: {move_in}\nStay: {stay}"


async def _send(user: User, subject: str, paragraphs: list[str], link_text: str, path: str) -> None:
    """Send plain paragraphs and one link to a page of the site, as both text and HTML."""
    link = f"{settings.frontend_url}{path}"
    paragraphs = [f"Hi {user.full_name},", *paragraphs]
    text = "\n\n".join([*paragraphs, f"{link_text}:\n{link}"]) + "\n"
    # <br> rather than CSS, which some mail apps ignore.
    html = "".join(f"<p>{escape(paragraph).replace(chr(10), '<br>')}</p>" for paragraph in paragraphs)
    html += f'<p><a href="{escape(link)}">{escape(link_text)}</a></p>'
    await send_email(user.email, subject, text, html)


async def _email_owner(booking: Booking, subject: str, opening: str) -> None:
    """`subject` and `opening` may use {place} and {student}."""
    owner = await User.get(PydanticObjectId(booking.owner_id))
    if not owner or not owner.is_active:
        return
    listing = await Listing.get(PydanticObjectId(booking.listing_id))
    student = await User.get(PydanticObjectId(booking.student_id))
    names = {
        "place": _one_line(listing.title) if listing else "your property",
        "student": _one_line(student.full_name) if student else "A student",
    }
    paragraphs = [opening.format(**names), _stay_details(booking)]
    message = (booking.student_message or "").strip()
    if message:
        paragraphs.append(f"Their message:\n{message}")
    paragraphs.append(
        f"Please answer by {_local_time(request_expires_at(booking))}. After that, the request closes by itself."
    )
    await _send(owner, subject.format(**names), paragraphs, "Approve or reject it on your dashboard", "/owner")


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


async def email_student_update(booking: Booking) -> None:
    """Tell the student their booking was approved, declined, closed or cancelled by someone else.

    The change itself is already saved, so this never raises.
    """
    try:
        student = await User.get(PydanticObjectId(booking.student_id))
        if not student or not student.is_active:
            return
        listing = await Listing.get(PydanticObjectId(booking.listing_id))
        place = _one_line(listing.title) if listing else "the property"
        details = _stay_details(booking)
        my_bookings = ("See it in My bookings", "/bookings")
        find_another = ("Find another place", "/")

        if booking.status == "approved":
            if booking.room_name_snapshot and booking.seat_number:
                details += f"\nYour place: {_one_line(booking.room_name_snapshot)}, seat {booking.seat_number}"
            if listing:
                details += f"\nAddress: {_one_line(listing.address)}, {_one_line(listing.city)}"
            paragraphs = [f"Good news: your booking at {place} is approved.", details]
            owner = await User.get(PydanticObjectId(booking.owner_id))
            if owner:
                contact = [_one_line(owner.full_name), owner.email, owner.phone]
                paragraphs.append("Contact the owner to arrange your move:\n" + "\n".join(filter(None, contact)))
            await _send(student, f"Booking approved: {place}", paragraphs, *my_bookings)
        elif booking.status == "rejected":
            paragraphs = [f"Your booking request at {place} was declined."]
            if booking.resolution_note:
                paragraphs.append(booking.resolution_note)
            await _send(student, f"Booking request declined: {place}", [*paragraphs, details], *find_another)
        elif booking.status == "expired":
            paragraphs = [
                f"The owner didn't answer your booking request at {place} in time, so it was closed.",
                details,
                "You can ask again or choose another place.",
            ]
            await _send(student, f"Booking request closed: {place}", paragraphs, *find_another)
        elif booking.status == "cancelled":
            who = "The owner" if booking.cancelled_by == booking.owner_id else "UniNest"
            await _send(
                student, f"Booking cancelled: {place}", [f"{who} cancelled your booking at {place}.", details],
                *find_another,
            )
    except Exception:
        logger.exception("Could not email the student about booking %s", booking.id)


async def email_new_message(conversation: Conversation, message: Message) -> None:
    """Tell the other person about a new message. The message itself is already saved, so this never raises."""
    try:
        to_owner = message.sender_id == conversation.student_id
        recipient = await User.get(PydanticObjectId(conversation.owner_id if to_owner else conversation.student_id))
        if not recipient or not recipient.is_active:
            return
        sender = await User.get(PydanticObjectId(message.sender_id))
        name = _one_line(reviewer_name(sender.full_name if sender else None))
        place = _one_line(conversation.listing_title)
        await _send(
            recipient,
            f"New message about {place}",
            [f"{name} sent you a message about {place}:", message.text],
            "Read and reply on UniNest",
            "/messages",
        )
    except Exception:
        logger.exception("Could not email about message %s", message.id)
