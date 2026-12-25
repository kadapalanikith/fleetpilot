import logging
import uuid
from collections.abc import Awaitable, Callable
from datetime import UTC, datetime

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.database import get_session_factory
from app.core.exceptions import NotFoundError
from app.core.rls import set_rls_context
from app.integrations.traccar.websocket import TenantPositionEvent
from app.repositories.gps_device_repo import GpsDeviceRepository
from app.repositories.position_repo import PositionRepository
from app.repositories.vehicle_repo import VehicleRepository
from app.schemas.tracking import (
    FreshnessStatus,
    LiveVehicleStatusResponse,
    MovementStatus,
    PositionPointResponse,
    VehicleHistoryResponse,
    haversine_km,
)
from app.services.ws_hub import tracking_ws_hub

logger = logging.getLogger("fleetpilot.tracking")

PostIngestHook = Callable[
    [AsyncSession, uuid.UUID, uuid.UUID | None, TenantPositionEvent],
    Awaitable[None],
]
_post_ingest_hooks: list[PostIngestHook] = []


def register_post_ingest_hook(hook: PostIngestHook) -> None:
    if hook not in _post_ingest_hooks:
        _post_ingest_hooks.append(hook)


def classify_freshness(gps_time: datetime | None, now: datetime | None = None) -> FreshnessStatus:
    if gps_time is None:
        return "offline"
    settings = get_settings()
    ref = now or datetime.now(UTC)
    age_s = (ref - gps_time).total_seconds()
    if age_s <= settings.position_live_threshold_seconds:
        return "live"
    if age_s <= settings.position_delayed_threshold_seconds:
        return "delayed"
    if age_s <= settings.position_stale_threshold_seconds:
        return "stale"
    return "offline"


def classify_movement(freshness: FreshnessStatus, speed_kmh: float | None) -> MovementStatus:
    if freshness in ("stale", "offline") or speed_kmh is None:
        return "unknown"
    settings = get_settings()
    return "moving" if speed_kmh >= settings.position_moving_speed_kmh else "stopped"


class TrackingService:
    def __init__(self, db: AsyncSession) -> None:
        self._db = db
        self._positions = PositionRepository(db)
        self._vehicles = VehicleRepository(db)
        self._devices = GpsDeviceRepository(db)

    async def ingest_event(self, event: TenantPositionEvent) -> bool:
        """Persist a validated tenant-scoped GPS position and broadcast to authorized WS clients."""
        pos = event.position
        await set_rls_context(self._db, organization_id=event.organization_id)

        device = await self._devices.get_by_id(
            organization_id=event.organization_id,
            device_id=event.gps_device_id,
        )
        if device is None:
            return False

        inserted = await self._positions.insert_position_if_new(
            organization_id=event.organization_id,
            gps_device_id=device.id,
            vehicle_id=device.vehicle_id,
            traccar_position_id=pos.traccar_position_id,
            latitude=pos.latitude,
            longitude=pos.longitude,
            altitude_m=pos.altitude_m,
            speed_kmh=pos.speed_kmh,
            course_deg=pos.course_deg,
            valid=pos.valid,
            gps_time=pos.gps_time,
            server_time=pos.server_time,
            attributes=pos.attributes,
        )

        # Only valid positions update current live state
        if pos.valid:
            await self._positions.upsert_current_position(
                organization_id=event.organization_id,
                gps_device_id=device.id,
                vehicle_id=device.vehicle_id,
                latitude=pos.latitude,
                longitude=pos.longitude,
                altitude_m=pos.altitude_m,
                speed_kmh=pos.speed_kmh,
                course_deg=pos.course_deg,
                gps_time=pos.gps_time,
                server_time=pos.server_time,
            )

        for hook in _post_ingest_hooks:
            try:
                await hook(self._db, event.organization_id, device.vehicle_id, event)
            except Exception:
                logger.exception("Post-ingest hook failed for device=%s", device.id)

        await self._db.commit()

        if pos.valid:
            freshness = classify_freshness(pos.gps_time)
            movement = classify_movement(freshness, pos.speed_kmh)
            await tracking_ws_hub.broadcast(
                event.organization_id,
                {
                    "type": "position_update",
                    "organization_id": str(event.organization_id),
                    "gps_device_id": str(device.id),
                    "vehicle_id": str(device.vehicle_id) if device.vehicle_id else None,
                    "latitude": pos.latitude,
                    "longitude": pos.longitude,
                    "speed_kmh": pos.speed_kmh,
                    "course_deg": pos.course_deg,
                    "gps_time": pos.gps_time.isoformat(),
                    "freshness": freshness,
                    "movement_status": movement,
                },
            )
        return inserted

    async def get_live_fleet(
        self,
        *,
        organization_id: uuid.UUID,
    ) -> list[LiveVehicleStatusResponse]:
        vehicles = await self._vehicles.list_by_org(organization_id=organization_id, limit=200)
        current_by_device = await self._positions.list_current_by_org(
            organization_id=organization_id
        )
        now = datetime.now(UTC)

        items: list[LiveVehicleStatusResponse] = []
        for v in vehicles:
            dev_id = v.gps_device.id if v.gps_device else None
            cur = current_by_device.get(dev_id) if dev_id else None
            freshness = classify_freshness(cur.gps_time if cur else None, now=now)
            movement = classify_movement(freshness, cur.speed_kmh if cur else None)
            items.append(
                LiveVehicleStatusResponse(
                    vehicle_id=v.id,
                    vehicle_name=v.name,
                    registration_number=v.registration_number,
                    vehicle_type=v.vehicle_type.value,
                    driver_name=v.assigned_driver.full_name if v.assigned_driver else None,
                    gps_device_id=dev_id,
                    latitude=cur.latitude if cur else None,
                    longitude=cur.longitude if cur else None,
                    speed_kmh=cur.speed_kmh if cur else None,
                    course_deg=cur.course_deg if cur else None,
                    gps_time=cur.gps_time if cur else None,
                    freshness=freshness,
                    movement_status=movement,
                )
            )
        return items

    async def get_vehicle_history(
        self,
        *,
        organization_id: uuid.UUID,
        vehicle_id: uuid.UUID,
        from_dt: datetime,
        to_dt: datetime,
        limit: int = 1000,
    ) -> VehicleHistoryResponse:
        vehicle = await self._vehicles.get_by_id(
            organization_id=organization_id,
            vehicle_id=vehicle_id,
        )
        if vehicle is None:
            raise NotFoundError("Vehicle not found", code="vehicle_not_found")

        points = await self._positions.list_vehicle_history(
            organization_id=organization_id,
            vehicle_id=vehicle_id,
            from_dt=from_dt,
            to_dt=to_dt,
            limit=limit,
        )
        distance_km = 0.0
        for prev, curr in zip(points, points[1:], strict=False):
            distance_km += haversine_km(
                prev.latitude, prev.longitude, curr.latitude, curr.longitude
            )

        return VehicleHistoryResponse(
            vehicle_id=vehicle_id,
            point_count=len(points),
            estimated_distance_km=round(distance_km, 3),
            points=[PositionPointResponse.model_validate(p) for p in points],
        )


async def handle_traccar_position_event(event: TenantPositionEvent) -> None:
    factory = get_session_factory()
    async with factory() as db:
        await TrackingService(db).ingest_event(event)
