"""Slows down guessing and flooding by limiting how often something can be tried."""

import hashlib
import ipaddress
import math
import time
from dataclasses import dataclass
from datetime import datetime, timezone

from fastapi import HTTPException, Request
from pymongo import ReturnDocument
from pymongo.errors import DuplicateKeyError

from app.core.config import settings
from app.models.attempt_count import AttemptCount


@dataclass(frozen=True)
class Limit:
    name: str
    who: str
    maximum: int
    minutes: int

    @property
    def period(self) -> int:
        """Which period this is, counted since 1970."""
        return int(time.time() // (self.minutes * 60))

    def key(self, period: int) -> str:
        # Hashed, so the counts don't add another list of people's emails and addresses.
        return f"{self.name}:{period}:{hashlib.sha256(self.who.encode()).hexdigest()}"


def client_address(request: Request) -> str:
    """The visitor's network address, or their network's for IPv6, where one person has many."""
    address = request.headers.get(settings.CLIENT_IP_HEADER, "") if settings.CLIENT_IP_HEADER else ""
    address = address.strip() or (request.client.host if request.client else "unknown")
    try:
        parsed = ipaddress.ip_address(address)
        if parsed.version == 6 and not parsed.ipv4_mapped:
            return str(ipaddress.ip_network(f"{address}/64", strict=False))
    except ValueError:
        pass
    return address


async def count_attempt(*limits: Limit) -> list[str]:
    """Count one try against each limit, refusing it if one is used up.

    Counted before the try rather than after, so many at once can't slip through together.
    Returns what `forgive` needs to take the count back.
    """
    counts = AttemptCount.get_pymongo_collection()
    counted = []
    for limit in limits:
        period = limit.period
        ends = (period + 1) * limit.minutes * 60
        change = {
            "$inc": {"tries": 1},
            "$setOnInsert": {"expires_at": datetime.fromtimestamp(ends, timezone.utc)},
        }
        key = limit.key(period)
        try:
            item = await counts.find_one_and_update(
                {"_id": key}, change, upsert=True, return_document=ReturnDocument.AFTER
            )
        except DuplicateKeyError:
            # Two first tries at once: the other one created the count, so this adds to it.
            item = await counts.find_one_and_update({"_id": key}, change, return_document=ReturnDocument.AFTER)
        counted.append(key)
        if item and item["tries"] > limit.maximum:
            await forgive(counted)  # a refused try doesn't count
            wait = max(1, math.ceil(ends - time.time()))
            minutes = math.ceil(wait / 60)
            raise HTTPException(
                status_code=429,
                detail=f"Too many attempts. Try again in {minutes} minute{'' if minutes == 1 else 's'}.",
                headers={"Retry-After": str(wait)},
            )
    return counted


async def forgive(keys: list[str]) -> None:
    await AttemptCount.get_pymongo_collection().update_many({"_id": {"$in": keys}}, {"$inc": {"tries": -1}})
