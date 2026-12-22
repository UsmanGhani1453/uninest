"""Messages between students and owners. Each side sees the other's name, never their email or phone."""

from datetime import datetime, timedelta, timezone

from beanie import PydanticObjectId
from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Request
from pymongo import ReturnDocument
from pymongo.errors import DuplicateKeyError, PyMongoError

from app.core.dependencies import require_roles
from app.models.booking import Booking
from app.models.conversation import Conversation, Message
from app.models.listing import Listing
from app.models.notification import Notification
from app.models.safety import Block, Report
from app.models.user import User
from app.routers.bookings import admin_user_ids, documents_by_id
from app.schemas.conversation import ConversationStart, MessageCreate, ReportCreate
from app.services.after_reply import do_after_reply
from app.services.attempts import Limit, count_attempt
from app.services.blocks import blocks_with, is_blocked_between
from app.services.booking_emails import email_new_message
from app.services.email_confirmation import require_confirmed_email
from app.services.ratings import reviewer_name
from app.services.samples import refuse_sample

router = APIRouter(prefix="/conversations", tags=["messages"])

MAX_SHOWN = 200
PREVIEW_LENGTH = 120
# The page asks for new messages every few seconds, so someone seen this recently has it open.
READING_NOW = timedelta(minutes=1)

participant = require_roles("student", "owner")


def _side(conversation: Conversation, user: User) -> str:
    return "student" if conversation.student_id == str(user.id) else "owner"


def _other_id(conversation: Conversation, user: User) -> str:
    return conversation.owner_id if _side(conversation, user) == "student" else conversation.student_id


def conversation_dict(
    item: Conversation, user: User, people: dict[str, User], has_listing: bool, blocked_by_me: bool, blocked_me: bool
) -> dict:
    side = _side(item, user)
    other = people.get(_other_id(item, user))
    return {
        "id": str(item.id),
        "listing_id": item.listing_id,
        "listing_title": item.listing_title,
        "student_id": item.student_id,
        "other_name": reviewer_name(other.full_name) if other else "Someone who left",
        "other_avatar_url": other.avatar_url if other else None,
        "last_message_text": item.last_message_text,
        "last_message_mine": item.last_sender_id == str(user.id),
        "last_message_at": item.last_message_at,
        "unread_count": item.student_unread if side == "student" else item.owner_unread,
        "blocked": blocked_by_me,
        # Not possible once the listing or the other account is gone, or if either blocked the other.
        # Being blocked isn't told apart from the rest, so it can't start an argument elsewhere.
        "can_reply": has_listing and other is not None and other.is_active and not blocked_by_me and not blocked_me,
    }


async def conversation_dicts(items: list[Conversation], user: User) -> list[dict]:
    people = await documents_by_id(User, (person for item in items for person in (item.student_id, item.owner_id)))
    listings = await documents_by_id(Listing, (item.listing_id for item in items))
    blocked, blocked_me = await blocks_with(str(user.id), (_other_id(item, user) for item in items))
    return [
        conversation_dict(
            item, user, people, item.listing_id in listings,
            blocked_by_me=_other_id(item, user) in blocked, blocked_me=_other_id(item, user) in blocked_me,
        )
        for item in items
    ]


async def unread_messages(user: User) -> int:
    """How many conversations have something the user hasn't read."""
    if user.role not in ("student", "owner"):
        return 0
    return await Conversation.find({f"{user.role}_id": str(user.id), f"{user.role}_unread": {"$gt": 0}}).count()


async def _own_conversation(conversation_id: str, user: User) -> Conversation:
    item = await Conversation.get(conversation_id) if PydanticObjectId.is_valid(conversation_id) else None
    if not item or str(user.id) not in (item.student_id, item.owner_id):
        raise HTTPException(status_code=404, detail="Conversation not found")
    return item


async def _send(conversation: Conversation, text: str, user: User, tasks: BackgroundTasks) -> dict:
    side = _side(conversation, user)
    other_side = "owner" if side == "student" else "student"
    message = Message(conversation_id=str(conversation.id), sender_id=str(user.id), text=text)
    await message.insert()
    before = await Conversation.get_pymongo_collection().find_one_and_update(
        {"_id": conversation.id},
        {
            "$set": {
                "last_message_at": message.created_at,
                "last_message_text": " ".join(text.split())[:PREVIEW_LENGTH],
                "last_sender_id": str(user.id),
            },
            "$inc": {f"{other_side}_unread": 1},
        },
        return_document=ReturnDocument.BEFORE,
    )
    # One email per batch of unread messages, and none while they are reading along.
    seen_at = before[f"{other_side}_seen_at"]
    if before[f"{other_side}_unread"] == 0 and (seen_at is None or seen_at < message.created_at - READING_NOW):
        await do_after_reply(tasks, email_new_message, conversation, message)
    return message_dict(message, user)


def message_dict(message: Message, user: User) -> dict:
    return {
        "id": str(message.id),
        "text": message.text,
        "mine": message.sender_id == str(user.id),
        "created_at": message.created_at,
    }


async def _limit(user: User) -> None:
    await count_attempt(Limit("message", str(user.id), 60, 60))


@router.get("")
async def list_conversations(user: User = Depends(participant)) -> list[dict]:
    items = await Conversation.find(
        {f"{user.role}_id": str(user.id), "last_message_at": {"$ne": None}}
    ).sort(-Conversation.last_message_at).limit(MAX_SHOWN).to_list()
    return await conversation_dicts(items, user)


@router.post("", status_code=201)
async def start_conversation(
    payload: ConversationStart, tasks: BackgroundTasks, user: User = Depends(participant)
) -> dict:
    """Send a message about a listing or a booking, continuing the conversation if there is one."""
    require_confirmed_email(user)
    if payload.booking_id is not None:
        booking = await Booking.get(payload.booking_id) if PydanticObjectId.is_valid(payload.booking_id) else None
        if not booking or str(user.id) not in (booking.student_id, booking.owner_id):
            raise HTTPException(status_code=404, detail="Booking not found")
        listing = await Listing.get(PydanticObjectId(booking.listing_id))
        student_id = booking.student_id
        if not listing:
            raise HTTPException(status_code=404, detail="This place was removed, so messages about it are closed.")
    else:
        if user.role != "student":
            raise HTTPException(status_code=403, detail="Owners can message students who have contacted them.")
        listing = await Listing.get(payload.listing_id) if PydanticObjectId.is_valid(payload.listing_id) else None
        student_id = str(user.id)
        if not listing or not listing.is_public:
            raise HTTPException(status_code=404, detail="This place isn't available any more.")
        refuse_sample(listing)

    pair = {"listing_id": str(listing.id), "student_id": student_id}
    conversation = await Conversation.find_one(pair)
    if conversation is None:
        owner = await User.get(PydanticObjectId(listing.owner_id))
        if owner is None or owner.role != "owner" or not owner.is_active:
            raise HTTPException(status_code=409, detail="This owner can't receive messages.")
        if await is_blocked_between(student_id, listing.owner_id):
            raise HTTPException(status_code=403, detail="You can't message this person.")
        await count_attempt(Limit("conversation", str(user.id), 15, 24 * 60))
        await _limit(user)
        conversation = Conversation(**pair, owner_id=listing.owner_id, listing_title=listing.title)
        try:
            await conversation.insert()
        except DuplicateKeyError:
            # Both sides, or two tabs, started it at the same moment.
            conversation = await Conversation.find_one(pair)
    else:
        await _check_can_reply(conversation, user)
        await _limit(user)
    await _send(conversation, payload.text, user, tasks)
    (result,) = await conversation_dicts([await Conversation.get(conversation.id)], user)
    return result


async def _check_can_reply(conversation: Conversation, user: User) -> None:
    (current,) = await conversation_dicts([conversation], user)
    if not current["can_reply"]:
        raise HTTPException(status_code=409, detail="This conversation is closed.")


@router.get("/{conversation_id}/messages")
async def read_messages(conversation_id: str, user: User = Depends(participant)) -> dict:
    """The latest messages, oldest first. Opening them marks them as read."""
    item = await _own_conversation(conversation_id, user)
    side = _side(item, user)
    # Marked first, so a message arriving meanwhile stays unread rather than being missed.
    await Conversation.get_pymongo_collection().update_one(
        {"_id": item.id}, {"$set": {f"{side}_unread": 0, f"{side}_seen_at": datetime.now(timezone.utc)}}
    )
    messages = await Message.find(
        Message.conversation_id == str(item.id)
    ).sort([("created_at", -1), ("_id", -1)]).limit(MAX_SHOWN).to_list()
    (conversation,) = await conversation_dicts([item], user)
    return {
        "conversation": {**conversation, "unread_count": 0},
        "messages": [message_dict(message, user) for message in reversed(messages)],
    }


@router.post("/{conversation_id}/messages", status_code=201)
async def reply(
    conversation_id: str, payload: MessageCreate, tasks: BackgroundTasks, user: User = Depends(participant)
) -> dict:
    require_confirmed_email(user)
    item = await _own_conversation(conversation_id, user)
    await _check_can_reply(item, user)
    await _limit(user)
    return await _send(item, payload.text, user, tasks)


@router.put("/{conversation_id}/block", status_code=204)
async def block_person(conversation_id: str, user: User = Depends(participant)) -> None:
    """Block the other person everywhere on UniNest, not only in this conversation."""
    item = await _own_conversation(conversation_id, user)
    # An upsert, so blocking twice keeps one.
    await Block.get_pymongo_collection().update_one(
        {"blocker_id": str(user.id), "blocked_id": _other_id(item, user)},
        {"$setOnInsert": {"created_at": datetime.now(timezone.utc)}},
        upsert=True,
    )


@router.delete("/{conversation_id}/block", status_code=204)
async def unblock_person(conversation_id: str, user: User = Depends(participant)) -> None:
    item = await _own_conversation(conversation_id, user)
    await Block.find(Block.blocker_id == str(user.id), Block.blocked_id == _other_id(item, user)).delete()


@router.post("/{conversation_id}/report", status_code=204)
async def report_conversation(
    conversation_id: str, payload: ReportCreate, request: Request, user: User = Depends(participant)
) -> None:
    """Ask the admins to look at a conversation, which lets them read it."""
    item = await _own_conversation(conversation_id, user)
    await count_attempt(Limit("report", str(user.id), 10, 24 * 60))
    report = Report(
        conversation_id=str(item.id), reporter_id=str(user.id), reported_id=_other_id(item, user),
        reason=payload.reason, details=payload.details or None,
    )
    try:
        async with request.app.state.mongo_client.start_session() as session:
            async with await session.start_transaction():
                await report.insert(session=session)
                for admin_id in await admin_user_ids(session):
                    await Notification(
                        recipient_id=admin_id,
                        event_type="conversation_reported",
                        title="Conversation reported",
                        message=f"Someone reported a conversation about {item.listing_title}.",
                        listing_id=item.listing_id,
                    ).insert(session=session)
    except DuplicateKeyError as error:
        raise HTTPException(
            status_code=409, detail="You already reported this conversation. An admin will look at it."
        ) from error
    except PyMongoError as error:
        raise HTTPException(status_code=503, detail="Could not send your report. Please try again.") from error
