import asyncio
from uuid import uuid4

import pytest
from pymongo import AsyncMongoClient

from app.core.config import settings


@pytest.fixture(autouse=True)
def confirmation_emails() -> list:
    """The emails that signing up sends, kept apart so other tests can count their own."""
    return []


@pytest.fixture(autouse=True)
def sent_emails(monkeypatch, confirmation_emails) -> list:
    """Collects emails instead of sending them, so tests never reach a real inbox."""
    sent = []

    def deliver(message) -> None:
        is_confirmation = message["Subject"] == "Confirm your UniNest email address"
        (confirmation_emails if is_confirmation else sent).append(message)

    monkeypatch.setattr("app.services.email._deliver", deliver)
    return sent


@pytest.fixture(autouse=True)
def isolated_mongodb_database():
    original_database_name = settings.DATABASE_NAME
    test_database_name = f"{original_database_name}_test_{uuid4().hex}"
    settings.DATABASE_NAME = test_database_name
    try:
        yield
    finally:
        async def drop_test_database():
            client = AsyncMongoClient(settings.MONGODB_URL, serverSelectionTimeoutMS=5000)
            try:
                await client.drop_database(test_database_name)
            finally:
                await client.close()

        try:
            asyncio.run(drop_test_database())
        finally:
            settings.DATABASE_NAME = original_database_name
