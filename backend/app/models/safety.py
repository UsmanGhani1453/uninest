"""Blocking and reporting other people."""

from datetime import datetime, timezone
from typing import Literal

from beanie import Document
from pydantic import Field
from pymongo import ASCENDING, DESCENDING, IndexModel

ReportReason = Literal["scam", "abusive", "spam", "other"]


class Block(Document):
    """While this exists, neither person can message the other or ask for a seat in their place."""

    blocker_id: str
    blocked_id: str
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))

    class Settings:
        name = "blocks"
        indexes = [
            IndexModel([("blocker_id", ASCENDING), ("blocked_id", ASCENDING)], unique=True, name="blocked_once"),
            IndexModel([("blocked_id", ASCENDING)]),
        ]


class Report(Document):
    """A conversation someone asked the admins to look at. Admins can read it only while this is open."""

    conversation_id: str
    reporter_id: str
    reported_id: str
    reason: ReportReason
    details: str | None = None
    status: Literal["open", "handled"] = "open"
    handled_by: str | None = None
    handled_at: datetime | None = None
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))

    class Settings:
        name = "reports"
        indexes = [
            IndexModel([("status", ASCENDING), ("created_at", DESCENDING)]),
            IndexModel(
                [("conversation_id", ASCENDING), ("reporter_id", ASCENDING)],
                unique=True,
                partialFilterExpression={"status": "open"},
                name="one_open_report_per_person",
            ),
        ]
