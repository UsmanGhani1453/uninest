import asyncio
from contextlib import asynccontextmanager, suppress

from beanie import init_beanie
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from pymongo import AsyncMongoClient

from app.core.config import settings
from app.core.production import check_settings
from app.models import DOCUMENT_MODELS
from app.routers import (
    admin, areas, auth, bookings, conversations, listings, notifications, online_payments, payments, reviews,
    saved, scheduled, uploads,
)
from app.services.booking_expiry import follow_up_requests


# Many copies of the app may run at once, and a connection left open during a pause goes stale.
SERVERLESS_CONNECTIONS = {"maxPoolSize": 10, "maxIdleTimeMS": 60_000}


@asynccontextmanager
async def lifespan(app: FastAPI):
    check_settings(settings)
    client = AsyncMongoClient(
        settings.MONGODB_URL,
        serverSelectionTimeoutMS=5000,
        # Return UTC-aware datetimes so API responses carry an explicit offset.
        tz_aware=True,
        **SERVERLESS_CONNECTIONS if settings.SERVERLESS else {},
    )
    await client.admin.command("ping")
    await init_beanie(
        database=client[settings.DATABASE_NAME],
        document_models=DOCUMENT_MODELS,
    )
    app.state.mongo_client = client
    if settings.SERVERLESS:
        yield  # the host calls routers/scheduled.py instead
    else:
        follow_up_task = asyncio.create_task(follow_up_requests(client))
        yield
        follow_up_task.cancel()
        with suppress(asyncio.CancelledError):
            await follow_up_task
    await client.close()


app = FastAPI(title=settings.APP_NAME, version="0.1.0", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.frontend_origins_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(uploads.router)
app.include_router(auth.router, prefix=settings.API_V1_PREFIX)
app.include_router(listings.router, prefix=settings.API_V1_PREFIX)
app.include_router(areas.router, prefix=settings.API_V1_PREFIX)
app.include_router(bookings.router, prefix=settings.API_V1_PREFIX)
app.include_router(payments.router, prefix=settings.API_V1_PREFIX)
app.include_router(online_payments.router, prefix=settings.API_V1_PREFIX)
app.include_router(saved.router, prefix=settings.API_V1_PREFIX)
app.include_router(conversations.router, prefix=settings.API_V1_PREFIX)
app.include_router(notifications.router, prefix=settings.API_V1_PREFIX)
app.include_router(reviews.router, prefix=settings.API_V1_PREFIX)
app.include_router(admin.router, prefix=settings.API_V1_PREFIX)
app.include_router(scheduled.router, prefix=settings.API_V1_PREFIX)


@app.get("/", tags=["health"])
async def root():
    return {"name": settings.APP_NAME, "status": "ok", "docs": "/docs"}


@app.get("/health", tags=["health"])
async def health():
    return {"status": "ok"}
