from pathlib import Path
from uuid import uuid4

from fastapi import HTTPException, UploadFile
from starlette.concurrency import run_in_threadpool

MAX_SIZE = 5 * 1024 * 1024
UPLOAD_URL_PREFIX = "/uploads/"


def detect_image_type(content: bytes) -> str | None:
    """Return the file suffix for a JPEG, PNG or WebP file, judged by its bytes, not its declared type."""
    if content.startswith(b"\xff\xd8\xff"):
        return ".jpg"
    if content.startswith(b"\x89PNG\r\n\x1a\n"):
        return ".png"
    if len(content) >= 12 and content[:4] == b"RIFF" and content[8:12] == b"WEBP":
        return ".webp"
    return None


async def save_image(file: UploadFile, upload_dir: str = "uploads") -> str:
    content = await file.read(MAX_SIZE + 1)
    if len(content) > MAX_SIZE:
        raise HTTPException(status_code=413, detail="Image must be 5 MB or smaller")
    suffix = detect_image_type(content)
    if suffix is None:
        raise HTTPException(status_code=415, detail="Only JPEG, PNG, and WebP images are allowed")
    target_dir = Path(upload_dir)
    name = f"{uuid4().hex}{suffix}"

    def write() -> None:
        target_dir.mkdir(parents=True, exist_ok=True)
        (target_dir / name).write_bytes(content)

    await run_in_threadpool(write)
    return f"{UPLOAD_URL_PREFIX}{name}"


def uploaded_file_path(url: str, upload_dir: str = "uploads") -> Path | None:
    """Map an /uploads/<name> URL to its file, or None for external URLs and unsafe names."""
    if not url.startswith(UPLOAD_URL_PREFIX):
        return None
    name = url[len(UPLOAD_URL_PREFIX):]
    if not name or "/" in name or "\\" in name or name.startswith("."):
        return None
    return Path(upload_dir) / name
