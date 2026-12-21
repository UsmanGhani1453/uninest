"""Add six verified sample listings, with photos, for demos and local development.

Run from the backend folder: python -m scripts.seed_demo
It uses DATABASE_NAME and UPLOAD_DIR from the environment or .env, like the app.
Running it again adds only what is missing, so it never creates duplicates.
"""

import asyncio
import shutil
from datetime import datetime, timezone
from getpass import getpass
from pathlib import Path

from beanie import init_beanie
from pymongo import AsyncMongoClient

from app.core.config import settings
from app.core.security import hash_password
from app.models import Booking, Listing, Notification, Review, User
from app.models.listing import ListingRoom
from app.services.storage import UPLOAD_URL_PREFIX

DEMO_OWNER_EMAIL = "demo.owner@example.com"
DEMO_OWNER_NAME = "Demo Owner"
PHOTO_DIR = Path(__file__).resolve().parent.parent / "demo" / "photos"

DEMO_LISTINGS = [
    {
        "title": "Sunny hostel rooms near UOL",
        "accommodation_type": "hostel",
        "area": "Johar Town",
        "address": "45-B Khayaban-e-Firdousi, Johar Town",
        "rent_per_month": 18000,
        "security_deposit": 18000,
        "bathrooms": 3,
        "rooms": [("Room 1", 4), ("Room 2", 4), ("Room 3", 3)],
        "university_names": ["UOL", "UMT"],
        "amenities": ["WiFi", "Laundry", "Meals included", "Generator backup"],
        "photo": "hostel-sunny.jpg",
        "description": (
            "Bright shared rooms a short rickshaw ride from the University of Lahore. "
            "Each student gets a bunk, a locker and a shelf.\n\n"
            "Two meals a day, weekly laundry and electricity are included in the rent."
        ),
    },
    {
        "title": "Furnished apartment by Gulberg Main",
        "accommodation_type": "apartment",
        "area": "Gulberg",
        "address": "12 Main Boulevard, Gulberg III",
        "rent_per_month": 32000,
        "security_deposit": 32000,
        "bathrooms": 2,
        "rooms": [("Bedroom 1", 2), ("Bedroom 2", 2)],
        "university_names": ["LUMS", "FCCU"],
        "amenities": ["Furnished", "Air conditioning", "Kitchen", "Parking"],
        "photo": "apartment-gulberg.jpg",
        "description": (
            "A fully furnished two-bedroom apartment with a shared lounge and kitchen, "
            "close to cafés, shops and the metro bus.\n\n"
            "Suits four students who want their own space and a quieter building."
        ),
    },
    {
        "title": "Quiet single room near GCU",
        "accommodation_type": "room",
        "area": "Anarkali",
        "address": "7 Lower Mall Road, near Anarkali",
        "rent_per_month": 15000,
        "security_deposit": 10000,
        "bathrooms": 1,
        "rooms": [("Single room", 1)],
        "university_names": ["GCU", "King Edward"],
        "amenities": ["WiFi", "Study desk", "Attached bath"],
        "photo": "room-gcu.jpg",
        "description": (
            "A calm private room with its own study desk and attached bathroom, "
            "a ten-minute walk from Government College University.\n\n"
            "The family lives downstairs; the room has a separate entrance."
        ),
    },
    {
        "title": "Girls hostel with study hall",
        "accommodation_type": "hostel",
        "area": "Model Town",
        "address": "88-C Model Town Extension",
        "rent_per_month": 21000,
        "security_deposit": 21000,
        "bathrooms": 4,
        "rooms": [("Room A", 2), ("Room B", 2), ("Room C", 3)],
        "university_names": ["UCP", "UOL"],
        "amenities": ["Security guard", "WiFi", "Study hall", "Meals included"],
        "photo": "hostel-study.jpg",
        "description": (
            "A secure hostel for female students, with a warden on site, CCTV at the gate "
            "and a quiet study hall open until midnight.\n\n"
            "Rooms have bunk beds, desks and chairs; three meals a day are included."
        ),
    },
    {
        "title": "Shared flat near Punjab University",
        "accommodation_type": "apartment",
        "area": "New Campus",
        "address": "3 Canal Bank Road, near PU New Campus",
        "rent_per_month": 16500,
        "security_deposit": 16500,
        "bathrooms": 2,
        "rooms": [("Bedroom 1", 2), ("Bedroom 2", 3)],
        "university_names": ["PU"],
        "amenities": ["WiFi", "Kitchen", "Sunny lounge"],
        "photo": "flat-pu.jpg",
        "description": (
            "A friendly shared flat with a sunny lounge, five minutes from Punjab University "
            "New Campus by bike.\n\n"
            "Flatmates share the kitchen and split utility bills equally."
        ),
    },
    {
        "title": "Budget room in Township",
        "accommodation_type": "room",
        "area": "Township",
        "address": "21 Block 4, Township",
        "rent_per_month": 12000,
        "security_deposit": 8000,
        "bathrooms": 1,
        "rooms": [("Main room", 2)],
        "university_names": ["UMT", "UCP"],
        "amenities": ["WiFi", "Wooden floors"],
        "photo": "room-township.jpg",
        "description": (
            "An affordable, sunlit room for two near the Township bus stop, "
            "with easy access to UMT and UCP.\n\n"
            "Ideal for students on a budget who don't need meals."
        ),
    },
]


def copy_photo(name: str, upload_dir: Path) -> str:
    """Copy a demo photo into the upload folder once and return its public URL."""
    stored_name = f"demo-{name}"
    target = upload_dir / stored_name
    if not target.exists():
        upload_dir.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(PHOTO_DIR / name, target)
    return f"{UPLOAD_URL_PREFIX}{stored_name}"


async def seed(ask_password) -> tuple[bool, int]:
    """Return whether the demo owner was created, and how many listings were added."""
    client = AsyncMongoClient(settings.MONGODB_URL, serverSelectionTimeoutMS=5000, tz_aware=True)
    try:
        await client.admin.command("ping")
        await init_beanie(
            database=client[settings.DATABASE_NAME],
            document_models=[User, Listing, Booking, Review, Notification],
        )

        owner = await User.find_one(User.email == DEMO_OWNER_EMAIL)
        created_owner = owner is None
        if owner is None:
            owner = User(
                full_name=DEMO_OWNER_NAME,
                email=DEMO_OWNER_EMAIL,
                password_hash=hash_password(ask_password()),
                role="owner",
            )
            await owner.insert()
        elif owner.role != "owner":
            raise ValueError(f"{DEMO_OWNER_EMAIL} exists but is not an owner account; nothing was added.")

        owner_id = str(owner.id)
        upload_dir = Path(settings.UPLOAD_DIR)
        added = 0
        for spec in DEMO_LISTINGS:
            if await Listing.find_one(Listing.owner_id == owner_id, Listing.title == spec["title"]):
                continue
            rooms = [ListingRoom(name=name, seat_count=seats) for name, seats in spec["rooms"]]
            await Listing(
                title=spec["title"],
                description=spec["description"],
                accommodation_type=spec["accommodation_type"],
                rent_per_month=spec["rent_per_month"],
                security_deposit=spec["security_deposit"],
                address=spec["address"],
                area=spec["area"],
                university_names=spec["university_names"],
                amenities=spec["amenities"],
                image_urls=[copy_photo(spec["photo"], upload_dir)],
                bedrooms=len(rooms),
                bathrooms=spec["bathrooms"],
                capacity=sum(room.seat_count for room in rooms),
                rooms=rooms,
                owner_id=owner_id,
                is_verified=True,
                reviewed_at=datetime.now(timezone.utc),
            ).insert()
            added += 1
        return created_owner, added
    finally:
        await client.close()


def ask_owner_password() -> str:
    password = getpass(f"Password for the new demo owner {DEMO_OWNER_EMAIL} (8-128 characters): ")
    if not 8 <= len(password) <= 128:
        raise ValueError("The password must contain between 8 and 128 characters.")
    if password != getpass("Confirm password: "):
        raise ValueError("Passwords do not match.")
    return password


def main() -> None:
    created_owner, added = asyncio.run(seed(ask_owner_password))
    if created_owner:
        print(f"Created the demo owner {DEMO_OWNER_EMAIL}.")
    print(f"Added {added} sample listing{'' if added == 1 else 's'} to the '{settings.DATABASE_NAME}' database.")


if __name__ == "__main__":
    main()
