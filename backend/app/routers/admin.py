from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Request
from beanie import PydanticObjectId
from pydantic import BaseModel, Field

from app.core.dependencies import require_roles
from app.models.conversation import Conversation, Message
from app.models.listing import Listing
from app.models.notification import Notification
from app.models.safety import Report
from app.routers.bookings import documents_by_id
from app.schemas.listing import ListingResponse
from app.models.user import User

router = APIRouter(prefix="/admin", tags=["administration"])


class ListingRejection(BaseModel):
    reason: str = Field(min_length=5, max_length=1000)


@router.get("/listings/pending", response_model=list[ListingResponse])
async def pending_listings(_: User = Depends(require_roles("admin"))):
    items = await Listing.find(
        Listing.is_verified == False,
        Listing.is_rejected != True,
    ).sort(-Listing.created_at).to_list()
    return [
        {
            "id": str(item.id),
            "title": item.title,
            "description": item.description,
            "accommodation_type": item.accommodation_type,
            "rent_per_month": item.rent_per_month,
            "security_deposit": item.security_deposit,
            "address": item.address,
            "area": item.area,
            "city": item.city,
            "university_names": item.university_names,
            "amenities": item.amenities,
            "image_urls": item.image_urls,
            "bedrooms": item.bedrooms,
            "bathrooms": item.bathrooms,
            "capacity": item.capacity,
            "rooms": [room.model_dump() for room in item.rooms],
            "pin": item.pin.model_dump() if item.pin else None,
            "owner_id": item.owner_id,
            "is_verified": item.is_verified,
            "is_available": item.is_available,
            "is_rejected": item.is_rejected,
            "verification_note": item.verification_note,
            "reviewed_at": item.reviewed_at.isoformat() if item.reviewed_at else None,
        }
        for item in items
    ]


async def save_decision(
    request: Request, item: Listing, admin: User, notification: Notification | None
) -> None:
    """Save a review decision together with the owner's notification, so neither happens alone."""
    async with request.app.state.mongo_client.start_session() as session:
        async with await session.start_transaction():
            await item.save(session=session)
            if notification and item.owner_id != str(admin.id):
                await notification.insert(session=session)


@router.patch("/listings/{listing_id}/verify")
async def verify_listing(
    listing_id: str, request: Request, user: User = Depends(require_roles("admin"))
):
    if not PydanticObjectId.is_valid(listing_id):
        raise HTTPException(status_code=404, detail="Listing not found")
    item = await Listing.get(listing_id)
    if not item:
        raise HTTPException(status_code=404, detail="Listing not found")
    if not item.rooms:
        raise HTTPException(
            status_code=409,
            detail="Add room and seat counts before verifying this listing.",
        )
    newly_public = not item.is_verified or item.is_rejected
    item.is_verified = True
    item.is_rejected = False
    item.verification_note = None
    item.reviewed_by = str(user.id)
    item.reviewed_at = datetime.now(timezone.utc)
    notification = Notification(
        recipient_id=item.owner_id,
        event_type="listing_approved",
        title="Listing approved",
        message=f"{item.title} passed review.",
        listing_id=str(item.id),
    )
    await save_decision(request, item, user, notification if newly_public else None)
    return {
        "id": str(item.id),
        "is_verified": item.is_verified,
        "is_rejected": item.is_rejected,
        "reviewed_by": item.reviewed_by,
        "reviewed_at": item.reviewed_at,
    }


@router.patch("/listings/{listing_id}/reject")
async def reject_listing(
    listing_id: str,
    payload: ListingRejection,
    request: Request,
    user: User = Depends(require_roles("admin")),
):
    if not PydanticObjectId.is_valid(listing_id):
        raise HTTPException(status_code=404, detail="Listing not found")
    item = await Listing.get(listing_id)
    if not item:
        raise HTTPException(status_code=404, detail="Listing not found")
    item.is_verified = False
    item.is_rejected = True
    item.verification_note = payload.reason.strip()
    item.reviewed_by = str(user.id)
    item.reviewed_at = datetime.now(timezone.utc)
    notification = Notification(
        recipient_id=item.owner_id,
        event_type="listing_rejected",
        title="Changes requested",
        message=f"{item.title} needs changes: {item.verification_note}",
        listing_id=str(item.id),
    )
    await save_decision(request, item, user, notification)
    return {
        "id": str(item.id),
        "is_verified": item.is_verified,
        "is_rejected": item.is_rejected,
        "verification_note": item.verification_note,
        "reviewed_by": item.reviewed_by,
        "reviewed_at": item.reviewed_at,
    }


def _person(user: User | None) -> dict | None:
    return {"name": user.full_name, "email": user.email, "role": user.role} if user else None


@router.get("/reports")
async def open_reports(_: User = Depends(require_roles("admin"))) -> list[dict]:
    """Reports nobody has handled yet, oldest first."""
    reports = await Report.find(Report.status == "open").sort(+Report.created_at).to_list()
    people = await documents_by_id(User, (person for item in reports for person in (item.reporter_id, item.reported_id)))
    conversations = await documents_by_id(Conversation, (item.conversation_id for item in reports))
    return [
        {
            "id": str(item.id),
            "reason": item.reason,
            "details": item.details,
            "created_at": item.created_at,
            "reporter": _person(people.get(item.reporter_id)),
            "reported": _person(people.get(item.reported_id)),
            "listing_title": conversations[item.conversation_id].listing_title
            if item.conversation_id in conversations else None,
        }
        for item in reports
    ]


async def _open_report(report_id: str) -> Report:
    item = await Report.get(report_id) if PydanticObjectId.is_valid(report_id) else None
    if not item or item.status != "open":
        raise HTTPException(status_code=404, detail="This report was already handled.")
    return item


@router.get("/reports/{report_id}/messages")
async def reported_messages(report_id: str, _: User = Depends(require_roles("admin"))) -> list[dict]:
    """The latest messages of a reported conversation, oldest first. Only while the report is open."""
    report = await _open_report(report_id)
    messages = await Message.find(
        Message.conversation_id == report.conversation_id
    ).sort([("created_at", -1), ("_id", -1)]).limit(200).to_list()
    return [
        {
            "id": str(message.id),
            "text": message.text,
            "from_reported": message.sender_id == report.reported_id,
            "created_at": message.created_at,
        }
        for message in reversed(messages)
    ]


@router.patch("/reports/{report_id}/handled", status_code=204)
async def handle_report(report_id: str, user: User = Depends(require_roles("admin"))) -> None:
    item = await _open_report(report_id)
    item.status = "handled"
    item.handled_by = str(user.id)
    item.handled_at = datetime.now(timezone.utc)
    await item.save()
