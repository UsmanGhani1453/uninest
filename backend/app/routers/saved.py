from datetime import datetime, timezone

from beanie import PydanticObjectId
from fastapi import APIRouter, Depends, HTTPException

from app.core.dependencies import require_roles
from app.models.listing import Listing
from app.models.saved_place import SavedPlace
from app.models.user import User
from app.routers.bookings import documents_by_id
from app.routers.listings import to_responses
from app.services.accounts import suspended_owner_ids
from app.services.samples import refuse_sample

router = APIRouter(prefix="/saved", tags=["saved places"])

MAX_SAVED = 100


@router.get("")
async def saved_places(user: User = Depends(require_roles("student"))) -> dict:
    """The student's saved places, latest first. Ones that aren't public now are only counted."""
    saved = await SavedPlace.find(SavedPlace.student_id == str(user.id)).sort(-SavedPlace.created_at).to_list()
    found = await documents_by_id(Listing, (item.listing_id for item in saved))
    listings = [found[item.listing_id] for item in saved if item.listing_id in found]
    suspended = await suspended_owner_ids()
    public = [listing for listing in listings if listing.is_public and listing.owner_id not in suspended]
    return {"listings": await to_responses(public), "unavailable_count": len(listings) - len(public)}


@router.put("/{listing_id}", status_code=204)
async def save_place(listing_id: str, user: User = Depends(require_roles("student"))) -> None:
    listing = await Listing.get(listing_id) if PydanticObjectId.is_valid(listing_id) else None
    if not listing or not listing.is_public or listing.owner_id in await suspended_owner_ids():
        raise HTTPException(status_code=404, detail="This place isn't available any more.")
    refuse_sample(listing)
    place = {"student_id": str(user.id), "listing_id": str(listing.id)}
    if (
        not await SavedPlace.find_one(place)
        and await SavedPlace.find(SavedPlace.student_id == str(user.id)).count() >= MAX_SAVED
    ):
        raise HTTPException(
            status_code=409, detail=f"You can save up to {MAX_SAVED} places. Remove one to save another."
        )
    # An upsert, so saving twice, even at the same moment, keeps one.
    await SavedPlace.get_pymongo_collection().update_one(
        place, {"$setOnInsert": {"created_at": datetime.now(timezone.utc)}}, upsert=True
    )


@router.delete("/{listing_id}", status_code=204)
async def remove_saved_place(listing_id: str, user: User = Depends(require_roles("student"))) -> None:
    await SavedPlace.find(SavedPlace.student_id == str(user.id), SavedPlace.listing_id == listing_id).delete()
