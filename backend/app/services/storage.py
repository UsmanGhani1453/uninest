from pathlib import Path
from uuid import uuid4

from fastapi import HTTPException, UploadFile

from app.models.stored_image import StoredImage

# The website shrinks photos to well under this before sending them.
MAX_SIZE = 2 * 1024 * 1024
UPLOAD_URL_PREFIX = "/uploads/"
CONTENT_TYPES = {".jpg": "image/jpeg", ".png": "image/png", ".webp": "image/webp"}


def detect_image_type(content: bytes) -> str | None:
    """Return the file suffix for a JPEG, PNG or WebP file, judged by its bytes, not its declared type."""
    if content.startswith(b"\xff\xd8\xff"):
        return ".jpg"
    if content.startswith(b"\x89PNG\r\n\x1a\n"):
        return ".png"
    if len(content) >= 12 and content[:4] == b"RIFF" and content[8:12] == b"WEBP":
        return ".webp"
    return None


async def save_image(file: UploadFile) -> str:
    """Keep an uploaded photo in the database and return its URL."""
    content = await file.read(MAX_SIZE + 1)
    if len(content) > MAX_SIZE:
        raise HTTPException(status_code=413, detail="Image must be 2 MB or smaller")
    suffix = detect_image_type(content)
    if suffix is None:
        raise HTTPException(status_code=415, detail="Only JPEG, PNG, and WebP images are allowed")
    name = f"{uuid4().hex}{suffix}"
    await StoredImage(id=name, content_type=CONTENT_TYPES[suffix], content=content).insert()
    return f"{UPLOAD_URL_PREFIX}{name}"


def uploaded_file_path(url: str, upload_dir: str = "uploads") -> Path | None:
    """Map an /uploads/<name> URL to its file, or None for external URLs and unsafe names."""
    if not url.startswith(UPLOAD_URL_PREFIX):
        return None
    name = url[len(UPLOAD_URL_PREFIX):]
    if not name or "/" in name or "\\" in name or name.startswith("."):
        return None
    return Path(upload_dir) / name
