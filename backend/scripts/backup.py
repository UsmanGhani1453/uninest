"""Save the whole database, photos included, to one file on this computer, or put a saved file back.

Run from the backend folder:
    python -m scripts.backup save
    python -m scripts.backup restore backups/<file>.zip

It uses MONGODB_URL and DATABASE_NAME from the environment or .env, like the app.
Backups contain people's names, emails and phone numbers, so keep them private.
"""

import argparse
import zipfile
from datetime import datetime
from pathlib import Path

import bson
from bson.codec_options import CodecOptions
from bson.raw_bson import RawBSONDocument
from pymongo import MongoClient
from pymongo.database import Database
from pymongo.errors import PyMongoError

from app.core.config import settings

BACKUP_DIR = Path(__file__).resolve().parent.parent / "backups"
# These only matter for minutes or hours, and links in old emails shouldn't work again.
TEMPORARY = {"attempt_counts", "password_resets", "email_confirmations"}
BATCH = 100
RAW = CodecOptions(document_class=RawBSONDocument)


def collection_names(database: Database) -> list[str]:
    names = database.list_collection_names(filter={"type": "collection"})
    return sorted(name for name in names if not name.startswith("system.") and name not in TEMPORARY)


def save(database: Database, folder: Path = BACKUP_DIR) -> tuple[Path, dict[str, int]]:
    """Write every collection to a new zip file. Returns its path and how many records it holds."""
    folder.mkdir(parents=True, exist_ok=True)
    target = folder / f"{database.name}-{datetime.now():%Y%m%d-%H%M%S}.zip"
    unfinished = target.with_suffix(".part")
    counts = {}
    try:
        with zipfile.ZipFile(unfinished, "w", zipfile.ZIP_DEFLATED) as archive:
            for name in collection_names(database):
                counts[name] = 0
                with archive.open(f"{name}.bson", "w", force_zip64=True) as output:
                    for document in database.get_collection(name, codec_options=RAW).find():
                        output.write(document.raw)
                        counts[name] += 1
        # Only a complete file gets the .zip name.
        unfinished.replace(target)
    finally:
        unfinished.unlink(missing_ok=True)
    return target, counts


def restore(database: Database, source: Path) -> dict[str, int]:
    """Load a backup into a database that has no records yet, so it can never overwrite any."""
    with zipfile.ZipFile(source) as archive:
        damaged = archive.testzip()
        if damaged:
            raise ValueError(f"This backup is damaged ({damaged}); nothing was restored.")
        used = [name for name in collection_names(database) if database[name].find_one({}, {"_id": 1})]
        if used:
            raise ValueError(
                f"The '{database.name}' database already has records ({', '.join(used)}); nothing was restored."
            )
        counts = {}
        for entry in archive.namelist():
            name = entry.removesuffix(".bson")
            collection = database.get_collection(name, codec_options=RAW)
            counts[name] = 0
            batch = []
            with archive.open(entry) as data:
                for document in bson.decode_file_iter(data, codec_options=RAW):
                    batch.append(document)
                    counts[name] += 1
                    if len(batch) == BATCH:
                        collection.insert_many(batch)
                        batch = []
            if batch:
                collection.insert_many(batch)
    return counts


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    actions = parser.add_subparsers(dest="action", required=True)
    actions.add_parser("save", help="save the database to a new file")
    actions.add_parser("restore", help="load a file into an empty database").add_argument("file", type=Path)
    arguments = parser.parse_args()

    try:
        client = MongoClient(settings.MONGODB_URL, serverSelectionTimeoutMS=10000)
    except PyMongoError as error:
        raise SystemExit(f"That connection string doesn't work: {str(error)[:200]}") from None
    try:
        database = client[settings.DATABASE_NAME]
        client.admin.command("ping")
        host = client.address[0] if client.address else "the cluster"
        if arguments.action == "save":
            path, counts = save(database)
            if not any(counts.values()):
                path.unlink()
                raise SystemExit(f"'{database.name}' on {host} has no records, so nothing was saved. Is it the right one?")
            print(f"Saved '{database.name}' from {host} to {path}")
        else:
            if not arguments.file.is_file():
                raise SystemExit(f"There is no file at {arguments.file}.")
            print(f"Restoring into '{database.name}' on {host}...")
            try:
                counts = restore(database, arguments.file)
            except (ValueError, zipfile.BadZipFile) as error:
                raise SystemExit(str(error)) from None
        for name, count in counts.items():
            print(f"  {name}: {count}")
    except PyMongoError as error:
        raise SystemExit(f"The database didn't answer as expected: {str(error)[:200]}") from None
    finally:
        client.close()


if __name__ == "__main__":
    main()
