import uuid
from datetime import datetime

from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.exceptions import NotFoundError
from app.models.enums import TripStatus
from app.models.position import Position
from app.models.trip import Trip
from app.repositories.position_repo import PositionRepository
from app.repositories.vehicle_repo import VehicleRepository
from app.schemas.operations import TripDetailResponse, TripResponse
from app.schemas.tracking import PositionPointResponse, haversine_km


class TripService:
    def __init__(self, db: AsyncSession) -> None:
        self._db = db
        self._positions = PositionRepository(db)
        self._vehicles = VehicleRepository(db)

    async def detect_trips(
        self,
        *,
        organization_id: uuid.UUID,
        vehicle_id: uuid.UUID,
        from_time: datetime,
        to_time: datetime,
    ) -> list[TripResponse]:
        """Detect trips from valid historical positions using configurable movement/stop thresholds.

        Filters low-speed GPS jitter (<15m hops below moving threshold), splits trips when
        stopped longer than `trip_stop_duration_seconds` or after telemetry gaps exceeding
        `trip_max_gap_seconds`, and ignores micro-movements below `trip_min_distance_km`.
        """
        vehicle = await self._vehicles.get_by_id(
            organization_id=organization_id,
            vehicle_id=vehicle_id,
        )
        if vehicle is None:
            raise NotFoundError("Vehicle not found", code="vehicle_not_found")

        settings = get_settings()
        points = await self._positions.list_vehicle_history(
            organization_id=organization_id,
            vehicle_id=vehicle_id,
            from_dt=from_time,
            to_dt=to_time,
            limit=5000,
        )
        if len(points) < 2:
            return []

        segments: list[list[Position]] = []
        current: list[Position] = []
        stopped_since: datetime | None = None

        for pt in points:
            if not current:
                if pt.speed_kmh >= settings.position_moving_speed_kmh:
                    current = [pt]
                    stopped_since = None
                continue

            prev = current[-1]
            gap_s = (pt.gps_time - prev.gps_time).total_seconds()
            if gap_s > settings.trip_max_gap_seconds:
                segments.append(current)
                current = [pt] if pt.speed_kmh >= settings.position_moving_speed_kmh else []
                stopped_since = None
                continue

            step_m = haversine_km(prev.latitude, prev.longitude, pt.latitude, pt.longitude) * 1000.0
            is_moving = pt.speed_kmh >= settings.position_moving_speed_kmh or step_m >= 25.0

            if is_moving:
                current.append(pt)
                stopped_since = None
            else:
                if stopped_since is None:
                    stopped_since = pt.gps_time
                current.append(pt)
                stopped_for = (pt.gps_time - stopped_since).total_seconds()
                if stopped_for >= settings.trip_stop_duration_seconds:
                    segments.append(current)
                    current = []
                    stopped_since = None

        if len(current) >= 2:
            segments.append(current)

        # Replace previously detected trips in this exact window to keep detection idempotent
        await self._db.execute(
            delete(Trip).where(
                Trip.organization_id == organization_id,
                Trip.vehicle_id == vehicle_id,
                Trip.start_time >= from_time,
                Trip.end_time <= to_time,
            )
        )

        created: list[Trip] = []
        for seg in segments:
            if len(seg) < 2:
                continue
            dist_km = 0.0
            max_speed = 0.0
            for a, b in zip(seg, seg[1:], strict=False):
                step_km = haversine_km(a.latitude, a.longitude, b.latitude, b.longitude)
                # Ignore jitter hops <15m when speed is below moving threshold
                if step_km * 1000.0 >= 15.0 or b.speed_kmh >= settings.position_moving_speed_kmh:
                    dist_km += step_km
                max_speed = max(max_speed, a.speed_kmh, b.speed_kmh)

            if dist_km < settings.trip_min_distance_km:
                continue

            duration_s = max(1, int((seg[-1].gps_time - seg[0].gps_time).total_seconds()))
            avg_speed = round(dist_km / (duration_s / 3600.0), 2)
            trip = Trip(
                organization_id=organization_id,
                vehicle_id=vehicle_id,
                gps_device_id=seg[0].gps_device_id,
                status=TripStatus.COMPLETED,
                start_time=seg[0].gps_time,
                end_time=seg[-1].gps_time,
                start_lat=seg[0].latitude,
                start_lon=seg[0].longitude,
                end_lat=seg[-1].latitude,
                end_lon=seg[-1].longitude,
                distance_km=round(dist_km, 3),
                duration_seconds=duration_s,
                max_speed_kmh=round(max_speed, 2),
                avg_speed_kmh=avg_speed,
                point_count=len(seg),
            )
            self._db.add(trip)
            created.append(trip)

        await self._db.flush()
        responses = [TripResponse.model_validate(t) for t in created]
        await self._db.commit()
        return responses

    async def list_trips(
        self,
        *,
        organization_id: uuid.UUID,
        vehicle_id: uuid.UUID | None = None,
        from_time: datetime | None = None,
        to_time: datetime | None = None,
        limit: int = 100,
    ) -> list[TripResponse]:
        stmt = select(Trip).where(Trip.organization_id == organization_id)
        if vehicle_id is not None:
            stmt = stmt.where(Trip.vehicle_id == vehicle_id)
        if from_time is not None:
            stmt = stmt.where(Trip.start_time >= from_time)
        if to_time is not None:
            stmt = stmt.where(Trip.end_time <= to_time)
        stmt = stmt.order_by(Trip.start_time.desc()).limit(limit)
        rows = (await self._db.execute(stmt)).scalars().all()
        return [TripResponse.model_validate(t) for t in rows]

    async def get_trip_detail(
        self,
        *,
        organization_id: uuid.UUID,
        trip_id: uuid.UUID,
    ) -> TripDetailResponse:
        trip = (
            await self._db.execute(
                select(Trip).where(Trip.organization_id == organization_id, Trip.id == trip_id)
            )
        ).scalar_one_or_none()
        if trip is None:
            raise NotFoundError("Trip not found", code="trip_not_found")

        points = await self._positions.list_vehicle_history(
            organization_id=organization_id,
            vehicle_id=trip.vehicle_id,
            from_dt=trip.start_time,
            to_dt=trip.end_time,
            limit=2000,
        )
        return TripDetailResponse(
            trip=TripResponse.model_validate(trip),
            route_points=[PositionPointResponse.model_validate(p) for p in points],
        )
