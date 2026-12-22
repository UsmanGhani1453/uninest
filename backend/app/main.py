import asyncio
from contextlib import asynccontextmanager, suppress
from pathlib import Path

from beanie import init_beanie
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from pymongo import AsyncMongoClient

from app.core.config import settings
from app.models import Booking, Listing, Notification, PasswordReset, Review, User
from app.routers import admin, areas, auth, bookings, listings, notifications, reviews
from app.services.booking_expiry import keep_closing_unanswered_requests

UPLOAD_PATH = Path(settings.UPLOAD_DIR)
UPLOAD_PATH.mkdir(parents=True, exist_ok=True)


@asynccontextmanager
async def lifespan(app: FastAPI):
    client = AsyncMongoClient(
        settings.MONGODB_URL,
        serverSelectionTimeoutMS=5000,
        # Return UTC-aware datetimes so API responses carry an explicit offset.
        tz_aware=True,
    )
    await client.admin.command("ping")
    await init_beanie(
        database=client[settings.DATABASE_NAME],
        document_models=[User, Listing, Booking, Review, Notification, PasswordReset],
    )
    app.state.mongo_client = client
    expiry_task = asyncio.create_task(keep_closing_unanswered_requests(client))
    yield
    expiry_task.cancel()
    with suppress(asyncio.CancelledError):
        await expiry_task
    await client.close()


app = FastAPI(title=settings.APP_NAME, version="0.1.0", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.frontend_origins_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
app.mount("/uploads", StaticFiles(directory=str(UPLOAD_PATH)), name="uploads")

app.include_router(auth.router, prefix=settings.API_V1_PREFIX)
app.include_router(listings.router, prefix=settings.API_V1_PREFIX)
app.include_router(areas.router, prefix=settings.API_V1_PREFIX)
app.include_router(bookings.router, prefix=settings.API_V1_PREFIX)
app.include_router(notifications.router, prefix=settings.API_V1_PREFIX)
app.include_router(reviews.router, prefix=settings.API_V1_PREFIX)
app.include_router(admin.router, prefix=settings.API_V1_PREFIX)


@app.get("/", tags=["health"])
async def root():
    return {"name": settings.APP_NAME, "status": "ok", "docs": "/docs"}


@app.get("/health", tags=["health"])
async def health():
    return {"status": "ok"}
