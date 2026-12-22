import secrets

from fastapi import APIRouter, HTTPException, Request

from app.core.config import settings
from app.services.booking_expiry import check_once

router = APIRouter(prefix="/scheduled", tags=["scheduled"])


@router.get("/regular-checks", include_in_schema=False)
async def regular_checks(request: Request):
    """The checks that otherwise run inside the app every few minutes; see `schedules` in vercel.json."""
    expected = f"Bearer {settings.CRON_SECRET}".encode()
    given = request.headers.get("Authorization", "").encode()
    if not settings.CRON_SECRET or not secrets.compare_digest(given, expected):
        raise HTTPException(status_code=401, detail="Not allowed")
    await check_once(request.app.state.mongo_client)
    return {"status": "ok"}
