from fastapi import APIRouter, HTTPException
from fastapi.responses import FileResponse, Response

from app.core.config import settings
from app.models.stored_image import StoredImage
from app.services.storage import UPLOAD_URL_PREFIX, uploaded_file_path

router = APIRouter(tags=["uploads"])

HEADERS = {
    # A photo's name never gets new content, so browsers can keep it instead of asking again.
    "Cache-Control": "public, max-age=31536000, immutable",
    "X-Content-Type-Options": "nosniff",
}


@router.api_route(UPLOAD_URL_PREFIX + "{name}", methods=["GET", "HEAD"], include_in_schema=False)
async def uploaded_image(name: str):
    stored = await StoredImage.get(name)
    if stored:
        return Response(stored.content, media_type=stored.content_type, headers=HEADERS)
    # Photos uploaded before they were kept in the database are still files.
    path = uploaded_file_path(f"{UPLOAD_URL_PREFIX}{name}", settings.UPLOAD_DIR)
    if path and path.is_file():
        return FileResponse(path, headers=HEADERS)
    raise HTTPException(status_code=404, detail="Photo not found")
