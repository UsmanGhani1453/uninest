from app.models.user import User


async def suspended_owner_ids() -> list[str]:
    """Owners whose listings must stay hidden. Looked up each time, so nothing on the listings can go stale."""
    rows = User.get_pymongo_collection().find({"role": "owner", "is_active": False}, {"_id": 1})
    return [str(row["_id"]) async for row in rows]
