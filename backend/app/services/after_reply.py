from collections.abc import Awaitable, Callable

from fastapi import BackgroundTasks

from app.core.config import settings


async def do_after_reply(tasks: BackgroundTasks, work: Callable[..., Awaitable[None]], *args) -> None:
    """Do slow work, such as sending an email, without making the visitor wait for it.

    A serverless host pauses the app as soon as it has replied, so there the work is finished first.
    """
    if settings.SERVERLESS:
        await work(*args)
    else:
        tasks.add_task(work, *args)
