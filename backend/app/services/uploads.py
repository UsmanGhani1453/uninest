from datetime import datetime, timedelta, timezone
from typing import Iterable

from app.core.config import settings
from app.models.listing import Listing
from app.models.stored_image import StoredImage
from app.models.user import User
from app.services.storage import UPLOAD_URL_PREFIX, uploaded_file_path

# Long enough for an owner to finish the listing the photo was uploaded for.
ABANDONED_AFTER = timedelta(days=2)


async def _is_used(url: str) -> bool:
    return bool(await Listing.find_one({"image_urls": url}) or await User.find_one({"avatar_url": url}))


async def delete_unused_uploads(urls: Iterable[str]) -> None:
    """Delete uploaded photos that no listing or profile uses any more."""
    for url in urls:
        path = uploaded_file_path(url, settings.UPLOAD_DIR)
        if path and not await _is_used(url):
            await StoredImage.find(StoredImage.id == path.name).delete()
            # Photos uploaded before they were kept in the database are still files.
            path.unlink(missing_ok=True)


async def delete_abandoned_uploads() -> int:
    """Delete photos that were uploaded but never saved to a listing. Returns how many."""
    images = StoredImage.get_pymongo_collection()
    old = images.find({"created_at": {"$lt": datetime.now(timezone.utc) - ABANDONED_AFTER}}, {"_id": 1})
    names = {item["_id"] async for item in old}
    if not names:
        return 0
    used = set(await Listing.get_pymongo_collection().distinct("image_urls"))
    used.update(await User.get_pymongo_collection().distinct("avatar_url"))
    abandoned = [name for name in names if f"{UPLOAD_URL_PREFIX}{name}" not in used]
    if not abandoned:
        return 0
    return (await images.delete_many({"_id": {"$in": abandoned}})).deleted_count
