"""Star ratings for listings, from students' reviews."""

from typing import Iterable

from app.models.review import Review

RatingSummary = tuple[float, int]


async def rating_summaries(listing_ids: Iterable[str]) -> dict[str, RatingSummary]:
    """Average rating (to one decimal) and review count per listing; listings with no reviews are left out."""
    ids = list(set(listing_ids))
    if not ids:
        return {}
    pipeline = [
        {"$match": {"listing_id": {"$in": ids}}},
        {"$group": {"_id": "$listing_id", "average": {"$avg": "$rating"}, "count": {"$sum": 1}}},
    ]
    rows = await Review.get_pymongo_collection().aggregate(pipeline)
    return {row["_id"]: (round(row["average"], 1), row["count"]) async for row in rows}


def reviewer_name(full_name: str | None) -> str:
    """"Ayesha K." - enough to feel personal without publishing a student's full name."""
    parts = (full_name or "").split()
    if not parts:
        return "A student"
    return parts[0] if len(parts) == 1 else f"{parts[0]} {parts[-1][0].upper()}."
