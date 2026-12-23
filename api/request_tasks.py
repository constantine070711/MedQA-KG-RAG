"""Bound async provider work and cancel it when its HTTP client disconnects."""

from __future__ import annotations

import asyncio
from collections.abc import Awaitable, Callable
from typing import TypeVar

T = TypeVar("T")


class RequestDisconnected(Exception):
    """The HTTP client left; provider work has been cancelled and awaited."""


async def run_request_task(
    operation: Awaitable[T],
    disconnected: Callable[[], Awaitable[bool]],
    *,
    timeout_seconds: float,
) -> T:
    """Cancel and await the owned operation on timeout, disconnect or parent exit."""
    task = asyncio.ensure_future(operation)
    stop = asyncio.Event()

    async def monitor() -> None:
        while not stop.is_set() and not await disconnected():
            if stop.is_set():
                return
            await asyncio.sleep(0.1)

    watcher = asyncio.create_task(monitor())
    try:
        done, _ = await asyncio.wait(
            {task, watcher},
            timeout=timeout_seconds,
            return_when=asyncio.FIRST_COMPLETED,
        )
        if task in done:
            return task.result()
        if watcher in done:
            # Propagate a disconnect-check failure rather than pretending completion.
            watcher.result()
            raise RequestDisconnected("HTTP client disconnected")
        raise TimeoutError("Request work exceeded its time budget")
    finally:
        stop.set()
        for owned in (task, watcher):
            if not owned.done():
                owned.cancel()
        await asyncio.gather(task, watcher, return_exceptions=True)
