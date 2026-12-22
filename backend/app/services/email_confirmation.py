import logging
import secrets
from datetime import datetime, timedelta, timezone
from html import escape

from beanie import PydanticObjectId
from fastapi import HTTPException

from app.core.config import settings
from app.models.email_confirmation import CONFIRMATION_LINK_LIFETIME, EmailConfirmation
from app.models.user import User
from app.services.email import send_email
from app.services.password_reset import MAX_PER_HOUR, MIN_GAP, hash_token

logger = logging.getLogger("uvicorn.error")


def require_confirmed_email(user: User) -> None:
    """Refuse actions that reach other people until the account's email address is confirmed."""
    if not user.is_verified and user.role != "admin":
        raise HTTPException(
            status_code=403,
            detail=f"Confirm your email address first, using the link we sent to {user.email}.",
        )


async def send_confirmation_link(user: User) -> bool:
    """Email a confirmation link. Returns False if one was sent too recently.

    Raises OSError if the email can't be sent.
    """
    now = datetime.now(timezone.utc)
    recent = await EmailConfirmation.find(
        {"user_id": str(user.id), "created_at": {"$gt": now - timedelta(hours=1)}}
    ).to_list()
    if len(recent) >= MAX_PER_HOUR or any(item.created_at > now - MIN_GAP for item in recent):
        return False

    token = secrets.token_urlsafe(32)
    confirmation = EmailConfirmation(user_id=str(user.id), token_hash=hash_token(token))
    await confirmation.insert()
    # After "#", the token never reaches web server logs or other sites.
    link = f"{settings.frontend_url}/confirm-email#token={token}"
    try:
        await send_email(
            user.email,
            "Confirm your UniNest email address",
            f"Hi {user.full_name},\n\n"
            f"Use this link to confirm your email address. It works for one day:\n\n{link}\n\n"
            "If you didn't create a UniNest account, ignore this email and don't open the link.\n",
            f"<p>Hi {escape(user.full_name)},</p>"
            "<p>Use this link to confirm your email address. It works for one day.</p>"
            f'<p><a href="{escape(link)}">Confirm my email address</a></p>'
            "<p>If you didn't create a UniNest account, ignore this email and don't open the link.</p>",
        )
    except OSError:
        await confirmation.delete()  # never arrived, so it shouldn't count towards the limits above
        raise
    return True


async def send_first_confirmation_link(user: User) -> None:
    """Runs after sign-up. The account already exists, so a failure is only logged; they can ask again."""
    try:
        await send_confirmation_link(user)
    except Exception:
        logger.exception("Could not send a confirmation email")


async def confirm_email(token: str) -> bool:
    """Confirm the address a valid link was sent to.

    The link stays usable until it expires, so opening it twice doesn't look like a failure.
    """
    found = await EmailConfirmation.find_one({
        "token_hash": hash_token(token),
        "created_at": {"$gt": datetime.now(timezone.utc) - CONFIRMATION_LINK_LIFETIME},
    })
    user = await User.get(PydanticObjectId(found.user_id)) if found else None
    if not user or not user.is_active:
        return False
    await user.set({"is_verified": True})
    return True
