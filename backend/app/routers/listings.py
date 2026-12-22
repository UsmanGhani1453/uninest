import re
from datetime import date
from typing import Literal

from fastapi import APIRouter, Depends, File, HTTPException, Query, Request, UploadFile
from beanie import PydanticObjectId
from pymongo.errors import PyMongoError
from app.core.dependencies import get_optional_user, require_roles
from app.models.booking import Booking
from app.models.listing import Listing, ListingRoom
from app.models.user import User
from app.routers.bookings import stay_end_date
from app.schemas.listing import ListingCreate, ListingUpdate, ListingResponse
from app.models.review import Review
from app.models.saved_place import SavedPlace
from app.services.accounts import suspended_owner_ids
from app.services.amenities import AmenityFilter, amenity_query
from app.services.areas import distance_m, find_area, find_university, listing_point, nearby_places
from app.services.attempts import Limit, count_attempt
from app.services.email_confirmation import require_confirmed_email
from app.services.ratings import RatingSummary, rating_summaries
from app.services.samples import samples_are_hidden
from app.services.storage import save_image
from app.services.uploads import delete_unused_uploads

router = APIRouter(prefix="/listings", tags=["listings"])

LISTING_CONTENT_FIELDS = set(ListingUpdate.model_fields) - {"is_available"}


def to_response(item: Listing, rating: RatingSummary | None = None) -> ListingResponse:
    point = listing_point(item.area, item.pin)
    if item.pin is not None:
        nearby = nearby_places(item.pin.lat, item.pin.lng)
    else:
        area = find_area(item.area)
        nearby = area["nearby"] if area else {}
    return ListingResponse(
        id=str(item.id), title=item.title, description=item.description,
        accommodation_type=item.accommodation_type, rent_per_month=item.rent_per_month,
        security_deposit=item.security_deposit, address=item.address, area=item.area,
        city=item.city, university_names=item.university_names, amenities=item.amenities,
        image_urls=item.image_urls, bedrooms=item.bedrooms, bathrooms=item.bathrooms,
        capacity=item.capacity, rooms=[room.model_dump() for room in item.rooms],
        owner_id=item.owner_id,
        # Nobody checked a sample, so it never counts as verified.
        is_verified=item.is_verified and not item.is_sample,
        is_sample=bool(item.is_sample),
        is_available=item.is_available, is_rejected=item.is_rejected,
        verification_note=item.verification_note,
        reviewed_at=item.reviewed_at.isoformat() if item.reviewed_at else None,
        pin=item.pin.model_dump() if item.pin else None,
        location={"lat": point[0], "lng": point[1], "approximate": point[2]} if point else None,
        nearby=nearby,
        rating=rating[0] if rating else None,
        review_count=rating[1] if rating else 0,
    )


async def to_responses(
    items: list[Listing], ratings: dict[str, RatingSummary] | None = None
) -> list[ListingResponse]:
    if ratings is None:
        ratings = await rating_summaries(str(item.id) for item in items)
    return [to_response(item, ratings.get(str(item.id))) for item in items]


ListingSort = Literal["newest", "price_low", "price_high", "rating"]

# Ties end on the id, so a listing never repeats or goes missing between pages.
NEWEST_FIRST = [("created_at", -1), ("_id", -1)]
# Real places always come before samples.
REAL_FIRST = ("is_sample", 1)
DATABASE_SORTS = {
    "price_low": [REAL_FIRST, ("rent_per_month", 1), *NEWEST_FIRST],
    "price_high": [REAL_FIRST, ("rent_per_month", -1), *NEWEST_FIRST],
}


@router.get("", response_model=list[ListingResponse])
async def search_listings(
    q: str | None = None,
    area: str | None = None,
    university: str | None = None,
    accommodation_type: str | None = None,
    min_rent: float | None = Query(default=None, ge=0),
    max_rent: float | None = Query(default=None, ge=0),
    near: str | None = Query(default=None, description="A campus name from GET /areas; results come nearest first"),
    within_km: float | None = Query(default=None, gt=0, le=50, description="With near: only places this close"),
    room: Literal["single", "shared"] | None = Query(
        default=None, description="Has a room with one seat, or a room with more than one"
    ),
    amenities: list[AmenityFilter] = Query(default=[], description="Repeat for more; places must have them all"),
    min_rating: float | None = Query(default=None, ge=1, le=5, description="Leaves out places with no reviews"),
    sort: ListingSort | None = Query(default=None, description="Default: nearest first with near, else newest"),
    skip: int = Query(default=0, ge=0),
    limit: int = Query(default=20, ge=1, le=100),
):
    campus = None
    if near and near.strip():
        campus = find_university(near)
        if campus is None:
            raise HTTPException(status_code=422, detail="Choose a university from the list.")

    filters: list = [
        Listing.is_available == True,
        Listing.is_verified == True,
        Listing.is_rejected != True,
        {"rooms.0": {"$exists": True}},
        {"owner_id": {"$nin": await suspended_owner_ids()}},
    ]
    if await samples_are_hidden():
        filters.append({"is_sample": {"$ne": True}})
    if area and area.strip():
        # Case-insensitive and partial, so "johar" finds "Johar Town".
        filters.append({"area": {"$regex": re.escape(area.strip()), "$options": "i"}})
    if accommodation_type:
        filters.append(Listing.accommodation_type == accommodation_type)
    if min_rent is not None:
        filters.append(Listing.rent_per_month >= min_rent)
    if max_rent is not None:
        filters.append(Listing.rent_per_month <= max_rent)
    if room:
        filters.append({"rooms.seat_count": 1 if room == "single" else {"$gt": 1}})
    filters.extend(amenity_query(amenity) for amenity in set(amenities))
    # Text filters run in the database so skip/limit paginate the filtered results.
    if university and university.strip():
        pattern = {"$regex": re.escape(university.strip()), "$options": "i"}
        filters.append({"university_names": pattern})
    if q and q.strip():
        pattern = {"$regex": re.escape(q.strip()), "$options": "i"}
        filters.append({"$or": [
            {"title": pattern},
            {"description": pattern},
            {"area": pattern},
            {"university_names": pattern},
        ]})

    query = Listing.find(*filters).sort(DATABASE_SORTS.get(sort, [REAL_FIRST, *NEWEST_FIRST]))
    if campus is None and min_rating is None and sort != "rating":
        return await to_responses(await query.skip(skip).limit(limit).to_list())

    # Distances and ratings aren't stored on listings, so those searches finish here; fine for the
    # city-sized catalogue UniNest serves. Python's sorts are stable, so ties keep the order above.
    items = await query.to_list()
    metres: dict[str, float] = {}
    if campus is not None:
        for item in items:
            point = listing_point(item.area, item.pin)
            if point is not None:
                metres[str(item.id)] = distance_m(campus["lat"], campus["lng"], point[0], point[1])
        furthest = float("inf") if within_km is None else within_km * 1000
        items = [item for item in items if str(item.id) in metres and metres[str(item.id)] <= furthest]
        if sort is None:
            items.sort(key=lambda item: (bool(item.is_sample), metres[str(item.id)]))
    ratings = None
    if min_rating is not None or sort == "rating":
        ratings = await rating_summaries(str(item.id) for item in items)
        if min_rating is not None:
            items = [item for item in items if ratings.get(str(item.id), (0, 0))[0] >= min_rating]
        if sort == "rating":
            # More reviews win a tie, and places without any come last.
            items.sort(key=lambda item: ratings.get(str(item.id), (0, 0)), reverse=True)
    responses = await to_responses(items[skip:skip + limit], ratings)
    for response in responses:
        if response.id in metres:
            response.distance_m = int(round(metres[response.id], -1))
    return responses


@router.get("/mine", response_model=list[ListingResponse])
async def my_listings(user: User = Depends(require_roles("owner", "admin"))):
    items = await Listing.find(Listing.owner_id == str(user.id)).sort(-Listing.created_at).to_list()
    return await to_responses(items)


@router.post("/images", status_code=201)
async def upload_listing_image(
    file: UploadFile = File(...),
    user: User = Depends(require_roles("owner", "admin")),
):
    require_confirmed_email(user)
    await count_attempt(Limit("upload", str(user.id), 60, 60))
    return {"url": await save_image(file)}


@router.get("/{listing_id}", response_model=ListingResponse)
async def get_listing(listing_id: str, user: User | None = Depends(get_optional_user)):
    """A public listing; its owner and admins can also open it while it's unpublished, to preview it."""
    if not PydanticObjectId.is_valid(listing_id):
        raise HTTPException(status_code=404, detail="Listing not found")
    item = await Listing.get(listing_id)
    if not item:
        raise HTTPException(status_code=404, detail="Listing not found")
    can_preview = user is not None and (user.role == "admin" or (user.role == "owner" and item.owner_id == str(user.id)))
    if not can_preview and (
        not item.is_public
        or item.owner_id in await suspended_owner_ids()
        or (item.is_sample and await samples_are_hidden())
    ):
        raise HTTPException(status_code=404, detail="Listing not found")
    (response,) = await to_responses([item])
    return response


@router.post("", response_model=ListingResponse, status_code=201)
async def create_listing(payload: ListingCreate, user: User = Depends(require_roles("owner", "admin"))):
    require_confirmed_email(user)
    room_data = [room.model_dump(exclude={"id"}) for room in payload.rooms]
    total_seats = sum(room["seat_count"] for room in room_data)
    item = Listing(
        **payload.model_dump(exclude={"rooms"}),
        rooms=[ListingRoom(**room) for room in room_data],
        bedrooms=len(room_data),
        capacity=total_seats,
        owner_id=str(user.id),
        is_verified=False,
        is_available=True,
    )
    await item.insert()
    return to_response(item)


@router.patch("/{listing_id}", response_model=ListingResponse)
async def update_listing(listing_id: str, payload: ListingUpdate, user: User = Depends(require_roles("owner", "admin"))):
    if not PydanticObjectId.is_valid(listing_id):
        raise HTTPException(status_code=404, detail="Listing not found")
    item = await Listing.get(listing_id)
    if not item or (item.owner_id != str(user.id) and user.role != "admin"):
        raise HTTPException(status_code=404, detail="Listing not found")
    changes = payload.model_dump(exclude_unset=True)
    content_before = item.model_dump(include=LISTING_CONTENT_FIELDS)
    if "rooms" in changes:
        current_rooms = {room.id: room for room in item.rooms}
        updated_rooms = []
        for room in changes.pop("rooms"):
            room_id = room.get("id")
            if room_id in current_rooms:
                updated_rooms.append(
                    current_rooms[room_id].model_copy(
                        update={"name": room["name"], "seat_count": room["seat_count"]}
                    )
                )
            else:
                updated_rooms.append(
                    ListingRoom(name=room["name"], seat_count=room["seat_count"])
                )

        approved_bookings = await Booking.find(
            Booking.listing_id == str(item.id),
            Booking.status == "approved",
        ).to_list()
        updated_by_id = {room.id: room for room in updated_rooms}
        for booking in approved_bookings:
            target = updated_by_id.get(booking.room_id or "")
            if target is None or (booking.seat_number or 0) > target.seat_count:
                raise HTTPException(
                    status_code=409,
                    detail="Room changes cannot remove a seat assigned to an approved booking.",
                )
        item.rooms = updated_rooms
        item.bedrooms = len(updated_rooms)
        item.capacity = sum(room.seat_count for room in updated_rooms)
    removed_images = set(item.image_urls) - set(changes.get("image_urls", item.image_urls))
    for key, value in changes.items():
        setattr(item, key, value)
    content_changed = item.model_dump(include=LISTING_CONTENT_FIELDS) != content_before
    # Owners re-enter review only when content really changed, or to resubmit a rejected listing.
    if user.role != "admin" and (content_changed or (item.is_rejected and changes.keys() - {"is_available"})):
        item.is_verified = False
        item.is_rejected = False
        item.verification_note = None
        item.reviewed_by = None
        item.reviewed_at = None
    await item.save()
    await delete_unused_uploads(removed_images)
    (response,) = await to_responses([item])
    return response


@router.delete("/{listing_id}", status_code=204)
async def delete_listing(
    listing_id: str, request: Request, user: User = Depends(require_roles("owner", "admin"))
):
    if not PydanticObjectId.is_valid(listing_id):
        raise HTTPException(status_code=404, detail="Listing not found")
    try:
        # Approving a booking also writes to the listing, so one can't slip in between this check and the delete.
        async with request.app.state.mongo_client.start_session() as session:
            async with await session.start_transaction():
                item = await Listing.get(listing_id, session=session)
                if not item or (item.owner_id != str(user.id) and user.role != "admin"):
                    raise HTTPException(status_code=404, detail="Listing not found")
                bookings = await Booking.find(
                    Booking.listing_id == listing_id,
                    {"status": {"$in": ["pending", "approved"]}},
                    session=session,
                ).to_list()
                # Bookings stay "approved" after the stay, so finished ones don't count.
                if any(
                    booking.status == "pending"
                    or stay_end_date(booking.move_in_date, booking.duration_months) > date.today()
                    for booking in bookings
                ):
                    raise HTTPException(
                        status_code=409,
                        detail=(
                            "This listing has booking requests to answer, or current or upcoming stays. "
                            "Settle those first, or mark the listing unavailable instead."
                        ),
                    )
                await item.delete(session=session)
                # Past bookings and messages stay for history; the rest belongs only to this listing.
                await Review.find(Review.listing_id == listing_id, session=session).delete(session=session)
                await SavedPlace.find(SavedPlace.listing_id == listing_id, session=session).delete(session=session)
    except PyMongoError as error:
        raise HTTPException(
            status_code=503, detail="This listing changed while it was being deleted. Please try again."
        ) from error
    await delete_unused_uploads(item.image_urls)
