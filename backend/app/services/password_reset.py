import asyncio
import hashlib
import logging
import secrets
from datetime import datetime, timedelta, timezone
from html import escape

from beanie import PydanticObjectId

from app.core.config import settings
from app.models.password_reset import RESET_LINK_LIFETIME, PasswordReset
from app.models.user import User
from app.services.email import send_email

logger = logging.getLogger("uvicorn.error")

# Stops someone filling another person's inbox. Links already sent keep working meanwhile.
MIN_GAP = timedelta(minutes=1)
MAX_PER_HOUR = 5
# Longer than sending an email normally takes.
QUIET_SECONDS = 4


def hash_token(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


async def send_reset_link(email: str) -> None:
    """Email a reset link if an active account uses this address; otherwise do nothing."""
    user = await User.find_one(User.email == email.strip().lower())
    if not user or not user.is_active:
        return
    now = datetime.now(timezone.utc)
    recent = await PasswordReset.find(
        {"user_id": str(user.id), "created_at": {"$gt": now - timedelta(hours=1)}}
    ).to_list()
    if len(recent) >= MAX_PER_HOUR or any(item.created_at > now - MIN_GAP for item in recent):
        return

    token = secrets.token_urlsafe(32)
    reset = PasswordReset(user_id=str(user.id), token_hash=hash_token(token))
    await reset.insert()
    # After "#", the token never reaches web server logs or other sites.
    link = f"{settings.frontend_url}/reset-password#token={token}"
    try:
        await send_email(
            user.email,
            "Reset your UniNest password",
            f"Hi {user.full_name},\n\n"
            f"Use this link to choose a new password. It works once, for one hour:\n\n{link}\n\n"
            "If you didn't ask for this, ignore this email. Your password stays the same.\n",
            f"<p>Hi {escape(user.full_name)},</p>"
            "<p>Use this link to choose a new password. It works once, for one hour.</p>"
            f'<p><a href="{escape(link)}">Choose a new password</a></p>'
            "<p>If you didn't ask for this, ignore this email. Your password stays the same.</p>",
        )
    except OSError:
        logger.exception("Could not send a password reset email")
        await reset.delete()  # never arrived, so it shouldn't count towards the limits above


async def send_reset_link_quietly(email: str) -> None:
    """Where the visitor has to wait for this, don't let the time it takes show whether the account exists."""
    wait = asyncio.sleep(QUIET_SECONDS if settings.SERVERLESS else 0)
    result, _ = await asyncio.gather(send_reset_link(email), wait, return_exceptions=True)
    if isinstance(result, Exception):
        logger.error("Could not handle a password reset request", exc_info=result)


async def use_reset_token(token: str) -> User | None:
    """Return the account a valid link belongs to, and use the link up."""
    # Finding and deleting in one step means two requests can't both use the same link.
    found = await PasswordReset.get_pymongo_collection().find_one_and_delete({
        "token_hash": hash_token(token),
        "created_at": {"$gt": datetime.now(timezone.utc) - RESET_LINK_LIFETIME},
    })
    if not found:
        return None
    user = await User.get(PydanticObjectId(found["user_id"]))
    return user if user and user.is_active else None


async def cancel_reset_links(user: User) -> None:
    await PasswordReset.find(PasswordReset.user_id == str(user.id)).delete()
