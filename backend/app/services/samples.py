"""Sample listings show owners and students how UniNest looks before there are enough real places."""

from fastapi import HTTPException

from app.models.listing import Listing
from app.services.accounts import suspended_owner_ids

# With this many real places to show, the samples hide themselves.
ENOUGH_REAL_LISTINGS = 3


async def samples_are_hidden() -> bool:
    real = await Listing.find(
        Listing.is_available == True,  # noqa: E712 - a database query
        Listing.is_verified == True,  # noqa: E712
        Listing.is_rejected != True,  # noqa: E712
        {"rooms.0": {"$exists": True}},
        {"is_sample": {"$ne": True}},
        {"owner_id": {"$nin": await suspended_owner_ids()}},
    ).limit(ENOUGH_REAL_LISTINGS).count()
    return real >= ENOUGH_REAL_LISTINGS


def refuse_sample(listing: Listing) -> None:
    if listing.is_sample:
        raise HTTPException(status_code=409, detail="This is an example, not a real place.")
