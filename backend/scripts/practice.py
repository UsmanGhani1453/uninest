"""Fill a separate local practice database, so everything can be tried without touching real data.

Started by "Practise UniNest.cmd". Run it yourself from the backend folder: python -m scripts.practice
It only works with a database on this computer, and leaves an existing practice database as it is.

Sign in to the practice site with any of these addresses and PRACTICE_PASSWORD:
    demo.owner@example.com        the owner of the listings
    practice.student@example.com  a student with an approved booking
    practice.admin@example.com    the admin
"""

import asyncio
from datetime import date, timedelta

from beanie import init_beanie
from pymongo import AsyncMongoClient
from pymongo.errors import ConnectionFailure
from pymongo.uri_parser import parse_uri

from app.core.config import settings
from app.core.security import hash_password
from app.models import DOCUMENT_MODELS, Booking, Listing, User
from scripts.seed_demo import DEMO_OWNER_EMAIL, seed

PRACTICE_DATABASE = "uninest_practice"
# Only for the made-up accounts above, on this computer.
PRACTICE_PASSWORD = "Practice123!"
STUDENT_EMAIL = "practice.student@example.com"
ADMIN_EMAIL = "practice.admin@example.com"
LOCAL_HOSTS = {"localhost", "127.0.0.1", "::1"}


async def fill() -> bool:
    """Return whether anything was added."""
    if settings.MONGODB_URL.startswith("mongodb+srv") or any(
        host not in LOCAL_HOSTS for host, _ in parse_uri(settings.MONGODB_URL)["nodelist"]
    ):
        raise ValueError("The practice copy only works with a database on this computer.")
    settings.DATABASE_NAME = PRACTICE_DATABASE
    client = AsyncMongoClient(settings.MONGODB_URL, serverSelectionTimeoutMS=5000, tz_aware=True)
    try:
        if await client[PRACTICE_DATABASE]["bookings"].find_one({}):
            return False
        # This uses and closes a connection of its own, so the models are connected again after it.
        await seed(lambda: PRACTICE_PASSWORD)
        await init_beanie(database=client[PRACTICE_DATABASE], document_models=DOCUMENT_MODELS)
        password_hash = hash_password(PRACTICE_PASSWORD)
        people = {}
        for email, name, role in ((STUDENT_EMAIL, "Practice Student", "student"), (ADMIN_EMAIL, "Practice Admin", "admin")):
            person = await User.find_one(User.email == email)
            if person is None:
                person = User(full_name=name, email=email, password_hash=password_hash, role=role, is_verified=True)
                await person.insert()
            people[role] = person
        owner = await User.find_one(User.email == DEMO_OWNER_EMAIL)
        listing = await Listing.find_one(Listing.owner_id == str(owner.id), Listing.accommodation_type == "hostel")
        rate = settings.BOOKING_COMMISSION_RATE
        await Booking(
            listing_id=str(listing.id),
            student_id=str(people["student"].id),
            owner_id=str(owner.id),
            move_in_date=date.today() + timedelta(days=14),
            duration_months=6,
            room_id=listing.rooms[0].id,
            room_name_snapshot=listing.rooms[0].name,
            seat_number=1,
            monthly_rent_snapshot=listing.rent_per_month,
            security_deposit_snapshot=listing.security_deposit,
            commission_rate_snapshot=rate,
            commission_amount_snapshot=round(listing.rent_per_month * rate, 2),
            status="approved",
        ).insert()
        return True
    finally:
        await client.close()


def main() -> None:
    try:
        added = asyncio.run(fill())
    except ConnectionFailure:
        raise SystemExit("Could not reach the local database. Is Docker Desktop running?")
    except ValueError as error:
        raise SystemExit(str(error))
    print("Practice data is ready." if added else "Using the practice data from last time.")


if __name__ == "__main__":
    main()
