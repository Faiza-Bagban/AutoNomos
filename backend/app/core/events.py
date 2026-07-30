"""In-memory per-run event bus used to stream agent status over SSE.

Single-process only (an asyncio.Queue per run_id) — sufficient for a single
free-tier backend instance (Render/Railway). If the app is ever scaled to
multiple processes/instances, this needs to move to a shared broker (e.g.
Redis pub/sub); documented as a known limitation in the README.
"""

import asyncio

from app.schemas.api import AgentEvent

_DONE = object()


class RunEventBus:
    def __init__(self) -> None:
        self._queues: dict[str, asyncio.Queue] = {}

    def register(self, run_id: str) -> asyncio.Queue:
        queue: asyncio.Queue = asyncio.Queue()
        self._queues[run_id] = queue
        return queue

    def get_queue(self, run_id: str) -> asyncio.Queue | None:
        return self._queues.get(run_id)

    async def publish(self, event: AgentEvent) -> None:
        queue = self._queues.get(event.run_id)
        if queue is not None:
            await queue.put(event)

    async def close(self, run_id: str) -> None:
        queue = self._queues.get(run_id)
        if queue is not None:
            await queue.put(_DONE)

    def discard(self, run_id: str) -> None:
        self._queues.pop(run_id, None)

    @staticmethod
    def is_done(item: object) -> bool:
        return item is _DONE


event_bus = RunEventBus()
