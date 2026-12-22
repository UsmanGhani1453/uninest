from typing import Iterable

from app.models.safety import Block


async def blocks_with(user_id: str, others: Iterable[str]) -> tuple[set[str], set[str]]:
    """Of these people: whom the user has blocked, and who has blocked the user."""
    ids = list(set(others))
    blocks = await Block.find({"$or": [
        {"blocker_id": user_id, "blocked_id": {"$in": ids}},
        {"blocked_id": user_id, "blocker_id": {"$in": ids}},
    ]}).to_list()
    return (
        {block.blocked_id for block in blocks if block.blocker_id == user_id},
        {block.blocker_id for block in blocks if block.blocked_id == user_id},
    )


async def is_blocked_between(first_id: str, second_id: str) -> bool:
    return any(await blocks_with(first_id, [second_id]))
