from datetime import date

from fastapi import APIRouter, Depends, HTTPException
from pymongo.errors import DuplicateKeyError
from beanie import PydanticObjectId
from app.core.dependencies import require_roles
from app.models.booking import Booking
from app.models.listing import Listing
from app.models.review import Review
from app.models.user import User
from app.schemas.review import ReviewCreate
from app.services.ratings import reviewer_name

router = APIRouter(prefix="/reviews", tags=["reviews"])


@router.post("", status_code=201)
async def create_review(payload: ReviewCreate, user: User = Depends(require_roles("student"))):
    if not PydanticObjectId.is_valid(payload.booking_id):
        raise HTTPException(status_code=404, detail="Booking not found")
    booking = await Booking.get(payload.booking_id)
    if not booking or booking.student_id != str(user.id) or booking.status != "approved":
        raise HTTPException(status_code=403, detail="Only students with approved bookings can review")
    if booking.move_in_date > date.today():
        raise HTTPException(status_code=403, detail="You can review this place after your move-in date")
    if await Review.find_one(Review.booking_id == str(booking.id)):
        raise HTTPException(status_code=409, detail="This booking already has a review")
    review = Review(
        listing_id=booking.listing_id, student_id=str(user.id),
        booking_id=str(booking.id), rating=payload.rating, comment=payload.comment,
    )
    try:
        await review.insert()
    except DuplicateKeyError:
        raise HTTPException(status_code=409, detail="This booking already has a review")
    return review_dict(review, user)


@router.get("/listing/{listing_id}")
async def listing_reviews(listing_id: str):
    if not PydanticObjectId.is_valid(listing_id):
        raise HTTPException(status_code=404, detail="Listing not found")
    items = await Review.find(Review.listing_id == listing_id).sort(-Review.created_at).to_list()
    student_ids = [PydanticObjectId(item.student_id) for item in items if PydanticObjectId.is_valid(item.student_id)]
    students = {str(student.id): student for student in await User.find({"_id": {"$in": student_ids}}).to_list()}
    return [review_dict(item, students.get(item.student_id)) for item in items]


def review_dict(review: Review, student: User | None) -> dict:
    return {
        "id": str(review.id),
        "listing_id": review.listing_id,
        "booking_id": review.booking_id,
        "rating": review.rating,
        "comment": review.comment,
        "reviewer_name": reviewer_name(student.full_name if student else None),
        "created_at": review.created_at,
    }
