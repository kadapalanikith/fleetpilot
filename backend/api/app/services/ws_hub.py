import asyncio
import logging
import uuid
from collections import defaultdict
from typing import Any

logger = logging.getLogger("fleetpilot.tracking.ws_hub")


class TenantWebSocketHub:
    """In-memory organization-scoped WebSocket broadcast hub with bounded queues.

    Guarantees strict tenant isolation: subscribers register under a verified
    organization_id and can only ever receive messages published to that same ID.
    """

    def __init__(self, max_queue_size: int = 100) -> None:
        self._max_queue_size = max_queue_size
        self._subscribers: dict[uuid.UUID, set[asyncio.Queue[dict[str, Any]]]] = defaultdict(set)

    def subscribe(self, organization_id: uuid.UUID) -> asyncio.Queue[dict[str, Any]]:
        queue: asyncio.Queue[dict[str, Any]] = asyncio.Queue(maxsize=self._max_queue_size)
        self._subscribers[organization_id].add(queue)
        return queue

    def unsubscribe(
        self,
        organization_id: uuid.UUID,
        queue: asyncio.Queue[dict[str, Any]],
    ) -> None:
        subs = self._subscribers.get(organization_id)
        if not subs:
            return
        subs.discard(queue)
        if not subs:
            self._subscribers.pop(organization_id, None)

    async def broadcast(self, organization_id: uuid.UUID, payload: dict[str, Any]) -> int:
        subs = list(self._subscribers.get(organization_id, ()))
        delivered = 0
        for queue in subs:
            if queue.full():
                try:
                    queue.get_nowait()  # Drop oldest frame on slow consumer
                except asyncio.QueueEmpty:
                    pass
            try:
                queue.put_nowait(payload)
                delivered += 1
            except asyncio.QueueFull:
                logger.warning("Dropping WS frame for slow consumer in org=%s", organization_id)
        return delivered


tracking_ws_hub = TenantWebSocketHub()
