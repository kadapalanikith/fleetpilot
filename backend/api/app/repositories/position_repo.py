import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.position import DeviceCurrentPosition, Position


class PositionRepository:
    def __init__(self, db: AsyncSession) -> None:
        self._db = db

    async def insert_position_if_new(
        self,
        *,
        organization_id: uuid.UUID,
        gps_device_id: uuid.UUID,
        vehicle_id: uuid.UUID | None,
        traccar_position_id: int | None,
        latitude: float,
        longitude: float,
        altitude_m: float,
        speed_kmh: float,
        course_deg: float,
        valid: bool,
        gps_time: datetime,
        server_time: datetime,
        attributes: dict[str, Any],
    ) -> bool:
        """Inserts a historical position; ignores duplicate (org, device, gps_time) rows."""
        stmt = (
            pg_insert(Position)
            .values(
                id=uuid.uuid4(),
                organization_id=organization_id,
                gps_device_id=gps_device_id,
                vehicle_id=vehicle_id,
                traccar_position_id=traccar_position_id,
                latitude=latitude,
                longitude=longitude,
                altitude_m=altitude_m,
                speed_kmh=speed_kmh,
                course_deg=course_deg,
                valid=valid,
                gps_time=gps_time,
                server_time=server_time,
                attributes_json=attributes,
            )
            .on_conflict_do_nothing(constraint="uq_positions_org_device_time")
        )
        result = await self._db.execute(stmt)
        return bool(result.rowcount)

    async def upsert_current_position(
        self,
        *,
        organization_id: uuid.UUID,
        gps_device_id: uuid.UUID,
        vehicle_id: uuid.UUID | None,
        latitude: float,
        longitude: float,
        altitude_m: float,
        speed_kmh: float,
        course_deg: float,
        gps_time: datetime,
        server_time: datetime,
    ) -> None:
        existing = (
            await self._db.execute(
                select(DeviceCurrentPosition).where(
                    DeviceCurrentPosition.organization_id == organization_id,
                    DeviceCurrentPosition.gps_device_id == gps_device_id,
                )
            )
        ).scalar_one_or_none()

        # Never overwrite a newer live position with an out-of-order stale packet
        if existing is not None and existing.gps_time > gps_time:
            return

        if existing is None:
            self._db.add(
                DeviceCurrentPosition(
                    gps_device_id=gps_device_id,
                    organization_id=organization_id,
                    vehicle_id=vehicle_id,
                    latitude=latitude,
                    longitude=longitude,
                    altitude_m=altitude_m,
                    speed_kmh=speed_kmh,
                    course_deg=course_deg,
                    gps_time=gps_time,
                    server_time=server_time,
                )
            )
        else:
            existing.vehicle_id = vehicle_id
            existing.latitude = latitude
            existing.longitude = longitude
            existing.altitude_m = altitude_m
            existing.speed_kmh = speed_kmh
            existing.course_deg = course_deg
            existing.gps_time = gps_time
            existing.server_time = server_time
        await self._db.flush()

    async def list_current_by_org(
        self,
        *,
        organization_id: uuid.UUID,
    ) -> dict[uuid.UUID, DeviceCurrentPosition]:
        rows = (
            (
                await self._db.execute(
                    select(DeviceCurrentPosition).where(
                        DeviceCurrentPosition.organization_id == organization_id
                    )
                )
            )
            .scalars()
            .all()
        )
        return {row.gps_device_id: row for row in rows}

    async def list_vehicle_history(
        self,
        *,
        organization_id: uuid.UUID,
        vehicle_id: uuid.UUID,
        from_dt: datetime,
        to_dt: datetime,
        limit: int = 1000,
    ) -> list[Position]:
        rows = (
            (
                await self._db.execute(
                    select(Position)
                    .where(
                        Position.organization_id == organization_id,
                        Position.vehicle_id == vehicle_id,
                        Position.valid.is_(True),
                        Position.gps_time >= from_dt,
                        Position.gps_time <= to_dt,
                    )
                    .order_by(Position.gps_time.asc())
                    .limit(limit)
                )
            )
            .scalars()
            .all()
        )
        return list(rows)
