import asyncio
import json
import logging
import uuid
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from datetime import UTC, datetime

import websockets
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.core.config import get_settings
from app.core.rls import set_rls_context
from app.integrations.traccar.client import TraccarClient
from app.integrations.traccar.mapper import NormalizedPosition, normalize_traccar_position
from app.integrations.traccar.schemas import TraccarSocketMessage
from app.models.enums import DeviceStatus
from app.models.gps_device import GpsDevice

logger = logging.getLogger("fleetpilot.traccar.websocket")


@dataclass(frozen=True)
class TenantPositionEvent:
    organization_id: uuid.UUID
    gps_device_id: uuid.UUID
    device_name: str
    position: NormalizedPosition


PositionCallback = Callable[[TenantPositionEvent], Awaitable[None]]


class TraccarWebSocketListener:
    """Maintains an authenticated WebSocket stream to Traccar /api/socket.

    Validates incoming payloads, resolves Traccar device IDs to active FleetPilot
    GpsDevice records, enforces organization ownership, and dispatches tenant-scoped
    position events to registered handlers. Reconnects with exponential backoff.
    """

    def __init__(
        self,
        *,
        client: TraccarClient,
        session_factory: async_sessionmaker[AsyncSession],
        on_position: PositionCallback | None = None,
    ) -> None:
        settings = get_settings()
        self._client = client
        self._session_factory = session_factory
        self._callbacks: list[PositionCallback] = [on_position] if on_position else []
        self._min_backoff = settings.traccar_ws_reconnect_min_seconds
        self._max_backoff = settings.traccar_ws_reconnect_max_seconds
        self._stop_event = asyncio.Event()
        self._task: asyncio.Task[None] | None = None
        self.connected: bool = False
        self.reconnect_attempts: int = 0

    def register_position_callback(self, callback: PositionCallback) -> None:
        self._callbacks.append(callback)

    @property
    def ws_url(self) -> str:
        base = self._client.base_url
        if base.startswith("https://"):
            return "wss://" + base[len("https://") :] + "/api/socket"
        if base.startswith("http://"):
            return "ws://" + base[len("http://") :] + "/api/socket"
        return f"ws://{base}/api/socket"

    def start(self) -> None:
        if self._task is None or self._task.done():
            self._stop_event.clear()
            self._task = asyncio.create_task(self._run_loop(), name="traccar-ws-listener")

    async def stop(self) -> None:
        self._stop_event.set()
        if self._task is not None:
            self._task.cancel()
            try:
                await self._task
            except asyncio.CancelledError:
                pass
            self._task = None
        self.connected = False

    async def _run_loop(self) -> None:
        backoff = self._min_backoff
        while not self._stop_event.is_set():
            try:
                jsessionid = await self._client.authenticate(force=True)
                async with websockets.connect(
                    self.ws_url,
                    additional_headers={"Cookie": f"JSESSIONID={jsessionid}"},
                    ping_interval=20,
                    ping_timeout=20,
                    close_timeout=5,
                ) as ws:
                    self.connected = True
                    backoff = self._min_backoff
                    logger.info("Connected to Traccar WebSocket stream")

                    async for raw_message in ws:
                        if self._stop_event.is_set():
                            break
                        await self.handle_raw_message(str(raw_message))
            except asyncio.CancelledError:
                break
            except Exception as exc:
                self.connected = False
                self.reconnect_attempts += 1
                logger.warning(
                    "Traccar WebSocket disconnected; reconnecting in %.1fs (%s)",
                    backoff,
                    type(exc).__name__,
                )
                try:
                    await asyncio.wait_for(self._stop_event.wait(), timeout=backoff)
                except TimeoutError:
                    pass
                backoff = min(backoff * 2.0, self._max_backoff)
        self.connected = False

    async def handle_raw_message(self, raw_message: str) -> list[TenantPositionEvent]:
        try:
            payload = json.loads(raw_message)
            msg = TraccarSocketMessage.model_validate(payload)
        except Exception as exc:
            logger.warning("Ignoring invalid Traccar WebSocket payload: %s", exc)
            return []

        if not msg.positions:
            return []

        dispatched: list[TenantPositionEvent] = []
        for raw_pos in msg.positions:
            normalized = normalize_traccar_position(raw_pos)
            event = await self._resolve_and_authorize_device(normalized)
            if event is None:
                continue
            dispatched.append(event)
            for callback in self._callbacks:
                try:
                    await callback(event)
                except Exception:
                    logger.exception("Position callback failed for device=%s", event.gps_device_id)
        return dispatched

    async def _resolve_and_authorize_device(
        self,
        position: NormalizedPosition,
    ) -> TenantPositionEvent | None:
        async with self._session_factory() as db:
            # Ingestion worker resolves mapping across tenants via explicit platform context
            await set_rls_context(db, is_platform_super_admin=True)
            result = await db.execute(
                select(GpsDevice).where(
                    GpsDevice.traccar_device_id == position.traccar_device_id,
                    GpsDevice.status == DeviceStatus.ACTIVE,
                )
            )
            device = result.scalar_one_or_none()
            if device is None:
                return None

            device.last_communication_at = datetime.now(UTC)
            if position.protocol:
                device.protocol = position.protocol
            await db.commit()

            return TenantPositionEvent(
                organization_id=device.organization_id,
                gps_device_id=device.id,
                device_name=device.name,
                position=position,
            )
