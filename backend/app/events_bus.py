"""In-process pub/sub event bus for real-time Server-Sent Events (SSE) streaming."""

from __future__ import annotations

import asyncio
from collections import defaultdict
import json
from typing import Any, AsyncGenerator


class IncidentEventBus:
    """Thread-safe / loop-aware pub/sub bus keyed by workspace_id."""

    def __init__(self) -> None:
        self._subscribers: dict[int, set[asyncio.Queue[str]]] = defaultdict(set)

    def publish(self, workspace_id: int, event_type: str, payload: dict[str, Any]) -> None:
        queues = list(self._subscribers.get(workspace_id, ()))
        if not queues:
            return
        message = f"event: {event_type}\ndata: {json.dumps(payload)}\n\n"
        for q in queues:
            try:
                q.put_nowait(message)
            except asyncio.QueueFull:
                pass

    async def subscribe(self, workspace_id: int) -> AsyncGenerator[str, None]:
        queue: asyncio.Queue[str] = asyncio.Queue(maxsize=100)
        self._subscribers[workspace_id].add(queue)
        try:
            yield f"event: connected\ndata: {json.dumps({'workspace_id': workspace_id})}\n\n"
            while True:
                try:
                    msg = await asyncio.wait_for(queue.get(), timeout=15.0)
                    yield msg
                except asyncio.TimeoutError:
                    yield ": keepalive\n\n"
        finally:
            self._subscribers[workspace_id].discard(queue)


incident_bus = IncidentEventBus()
