"""Job queue backends.

  InMemoryJobQueue  single process (desktop app, tests)
  RedisJobQueue     shared server: any app replica can pick up any job (BRPOP is atomic)
"""

from __future__ import annotations

import asyncio

from secondme.application.common.interfaces import IJobQueue

QUEUE_KEY = "secondme:jobs"


class InMemoryJobQueue(IJobQueue):
    def __init__(self):
        self._queue: asyncio.Queue | None = None

    def _q(self) -> asyncio.Queue:
        if self._queue is None:  # bind to the running loop lazily
            self._queue = asyncio.Queue()
        return self._queue

    async def push(self, job_id: str) -> None:
        self._q().put_nowait(job_id)

    async def pop(self, timeout: float) -> str | None:
        try:
            return await asyncio.wait_for(self._q().get(), timeout=timeout)
        except asyncio.TimeoutError:
            return None


class RedisJobQueue(IJobQueue):
    def __init__(self, url: str):
        import redis.asyncio as redis

        self._redis = redis.from_url(url, decode_responses=True)

    async def push(self, job_id: str) -> None:
        await self._redis.lpush(QUEUE_KEY, job_id)

    async def pop(self, timeout: float) -> str | None:
        item = await self._redis.brpop([QUEUE_KEY], timeout=max(1, int(timeout)))
        return item[1] if item else None


def make_queue(redis_url: str) -> IJobQueue:
    return RedisJobQueue(redis_url) if redis_url else InMemoryJobQueue()
