from typing import Iterable

from app.core.config import settings
from app.models.listing import Listing
from app.models.user import User
from app.services.storage import uploaded_file_path


async def delete_unused_uploads(urls: Iterable[str]) -> None:
    """Delete uploaded files that no listing or profile uses any more."""
    for url in urls:
        path = uploaded_file_path(url, settings.UPLOAD_DIR)
        if (
            path
            and not await Listing.find_one({"image_urls": url})
            and not await User.find_one({"avatar_url": url})
        ):
            path.unlink(missing_ok=True)
