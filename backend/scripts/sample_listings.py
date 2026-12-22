"""Add five listings that are clearly marked as samples, or remove them again.

Run from the backend folder:
    python -m scripts.sample_listings add
    python -m scripts.sample_listings remove

It uses MONGODB_URL and DATABASE_NAME from the environment or .env, like the app. Unlike the ones from
seed_demo, these are safe on the live site: nobody can request, message about or save them, and they
hide themselves once there are enough real listings.
"""

import argparse
import asyncio

from beanie import init_beanie
from pymongo import AsyncMongoClient
from pymongo.errors import PyMongoError

from app.core.config import settings
from app.models import DOCUMENT_MODELS, Listing
from app.services.uploads import delete_unused_uploads
from scripts.seed_demo import DEMO_LISTINGS, demo_listing

# Not an account, so nobody can sign in as the owner of a sample.
SAMPLE_OWNER = "uninest-samples"
SAMPLE_COUNT = 5
NOTE = "This is an example, not a real place. It shows how a listing looks on UniNest."


async def add() -> int:
    added = 0
    for spec in DEMO_LISTINGS[:SAMPLE_COUNT]:
        title = f"Sample: {spec['title']}"
        if await Listing.find_one(Listing.owner_id == SAMPLE_OWNER, Listing.title == title):
            continue
        # Their own photo names, so removing samples never touches the photos of the demo listings.
        listing = await demo_listing(spec, SAMPLE_OWNER, photo_prefix="sample")
        listing.is_sample = True
        listing.title = title
        listing.address = "No real address"
        listing.description = f"{NOTE}\n\n{spec['description']}"
        await listing.insert()
        added += 1
    return added


async def remove() -> int:
    samples = await Listing.find(Listing.is_sample == True).to_list()  # noqa: E712 - a database query
    for listing in samples:
        await listing.delete()
        await delete_unused_uploads(listing.image_urls)
    return len(samples)


async def run(action: str) -> int:
    client = AsyncMongoClient(settings.MONGODB_URL, serverSelectionTimeoutMS=10_000, tz_aware=True)
    try:
        await init_beanie(database=client[settings.DATABASE_NAME], document_models=DOCUMENT_MODELS)
        return await (add() if action == "add" else remove())
    finally:
        await client.close()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("action", choices=["add", "remove"])
    action = parser.parse_args().action
    try:
        count = asyncio.run(run(action))
    except PyMongoError as error:
        # The full message can hold the server's address, so only its kind is shown.
        raise SystemExit(f"Could not reach or change the database ({type(error).__name__}).")
    print(f"{'Added' if action == 'add' else 'Removed'} {count} sample listing{'' if count == 1 else 's'}.")


if __name__ == "__main__":
    main()
