import uuid

from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.exceptions import NotFoundError
from app.integrations.traccar.websocket import TenantPositionEvent
from app.models.enums import (
    AlertSeverity,
    AlertType,
    GeofenceGeometryType,
    GeofencePresenceState,
    GeofenceStatus,
)
from app.models.geofence import Geofence, GeofenceVehicle
from app.models.user import User
from app.repositories.vehicle_repo import VehicleRepository
from app.schemas.operations import (
    GeofenceCreateRequest,
    GeofenceResponse,
    GeofenceUpdateRequest,
)
from app.schemas.tracking import haversine_km
from app.services.alert_service import AlertService
from app.services.audit_service import AuditService


def _point_in_polygon(lat: float, lon: float, polygon: list[list[float]]) -> bool:
    inside = False
    n = len(polygon)
    if n < 3:
        return False
    j = n - 1
    for i in range(n):
        yi, xi = polygon[i][0], polygon[i][1]
        yj, xj = polygon[j][0], polygon[j][1]
        intersect = ((yi > lat) != (yj > lat)) and (
            lon < (xj - xi) * (lat - yi) / ((yj - yi) or 1e-12) + xi
        )
        if intersect:
            inside = not inside
        j = i
    return inside


def evaluate_geofence_membership(
    geofence: Geofence,
    *,
    lat: float,
    lon: float,
    previous_state: GeofencePresenceState,
    hysteresis_m: float = 15.0,
) -> bool:
    if geofence.geometry_type == GeofenceGeometryType.CIRCLE:
        if geofence.center_lat is None or geofence.center_lon is None or geofence.radius_m is None:
            return False
        dist_m = haversine_km(lat, lon, geofence.center_lat, geofence.center_lon) * 1000.0
        # Apply exit hysteresis to suppress GPS jitter along the perimeter
        effective_radius = (
            geofence.radius_m + hysteresis_m
            if previous_state == GeofencePresenceState.INSIDE
            else geofence.radius_m
        )
        return dist_m <= effective_radius

    if geofence.geometry_type == GeofenceGeometryType.POLYGON and geofence.polygon_json:
        return _point_in_polygon(lat, lon, geofence.polygon_json)
    return False


def _to_response(geofence: Geofence) -> GeofenceResponse:
    return GeofenceResponse(
        id=geofence.id,
        organization_id=geofence.organization_id,
        name=geofence.name,
        geometry_type=geofence.geometry_type,
        center_lat=geofence.center_lat,
        center_lon=geofence.center_lon,
        radius_m=geofence.radius_m,
        polygon_json=geofence.polygon_json,
        status=geofence.status,
        vehicle_ids=[link.vehicle_id for link in geofence.vehicle_links],
        created_at=geofence.created_at,
        updated_at=geofence.updated_at,
    )


class GeofenceService:
    def __init__(self, db: AsyncSession) -> None:
        self._db = db
        self._vehicles = VehicleRepository(db)
        self._audit = AuditService(db)

    async def create_geofence(
        self,
        *,
        organization_id: uuid.UUID,
        actor: User,
        payload: GeofenceCreateRequest,
        ip_address: str | None = None,
    ) -> GeofenceResponse:
        geofence = Geofence(
            organization_id=organization_id,
            name=payload.name.strip(),
            geometry_type=payload.geometry_type,
            center_lat=payload.center_lat,
            center_lon=payload.center_lon,
            radius_m=payload.radius_m,
            polygon_json=payload.polygon_coordinates,
            status=GeofenceStatus.ACTIVE,
        )
        self._db.add(geofence)
        await self._db.flush()
        await self._audit.record(
            action="geofence.created",
            resource_type="geofence",
            resource_id=str(geofence.id),
            organization_id=organization_id,
            actor_user_id=actor.id,
            metadata={"name": geofence.name, "geometry_type": geofence.geometry_type.value},
            ip_address=ip_address,
        )
        await self._db.refresh(geofence)
        response = _to_response(geofence)
        await self._db.commit()
        return response

    async def list_geofences(self, *, organization_id: uuid.UUID) -> list[GeofenceResponse]:
        rows = (
            (
                await self._db.execute(
                    select(Geofence)
                    .where(
                        Geofence.organization_id == organization_id,
                        Geofence.status != GeofenceStatus.ARCHIVED,
                    )
                    .order_by(Geofence.created_at.desc())
                )
            )
            .scalars()
            .all()
        )
        return [_to_response(g) for g in rows]

    async def update_geofence(
        self,
        *,
        organization_id: uuid.UUID,
        geofence_id: uuid.UUID,
        actor: User,
        payload: GeofenceUpdateRequest,
        ip_address: str | None = None,
    ) -> GeofenceResponse:
        geofence = (
            await self._db.execute(
                select(Geofence).where(
                    Geofence.organization_id == organization_id,
                    Geofence.id == geofence_id,
                )
            )
        ).scalar_one_or_none()
        if geofence is None:
            raise NotFoundError("Geofence not found", code="geofence_not_found")

        if payload.name is not None:
            geofence.name = payload.name.strip()
        if payload.center_lat is not None:
            geofence.center_lat = payload.center_lat
        if payload.center_lon is not None:
            geofence.center_lon = payload.center_lon
        if payload.radius_m is not None:
            geofence.radius_m = payload.radius_m
        if payload.polygon_coordinates is not None:
            geofence.polygon_json = payload.polygon_coordinates
        if payload.status is not None:
            geofence.status = payload.status

        await self._audit.record(
            action="geofence.updated",
            resource_type="geofence",
            resource_id=str(geofence.id),
            organization_id=organization_id,
            actor_user_id=actor.id,
            ip_address=ip_address,
        )
        await self._db.flush()
        await self._db.refresh(geofence)
        response = _to_response(geofence)
        await self._db.commit()
        return response

    async def archive_geofence(
        self,
        *,
        organization_id: uuid.UUID,
        geofence_id: uuid.UUID,
        actor: User,
        ip_address: str | None = None,
    ) -> GeofenceResponse:
        geofence = (
            await self._db.execute(
                select(Geofence).where(
                    Geofence.organization_id == organization_id,
                    Geofence.id == geofence_id,
                )
            )
        ).scalar_one_or_none()
        if geofence is None:
            raise NotFoundError("Geofence not found", code="geofence_not_found")

        geofence.status = GeofenceStatus.ARCHIVED
        await self._audit.record(
            action="geofence.archived",
            resource_type="geofence",
            resource_id=str(geofence.id),
            organization_id=organization_id,
            actor_user_id=actor.id,
            ip_address=ip_address,
        )
        await self._db.flush()
        await self._db.refresh(geofence)
        response = _to_response(geofence)
        await self._db.commit()
        return response

    async def assign_vehicles(
        self,
        *,
        organization_id: uuid.UUID,
        geofence_id: uuid.UUID,
        vehicle_ids: list[uuid.UUID],
        actor: User,
        ip_address: str | None = None,
    ) -> GeofenceResponse:
        geofence = (
            await self._db.execute(
                select(Geofence).where(
                    Geofence.organization_id == organization_id,
                    Geofence.id == geofence_id,
                )
            )
        ).scalar_one_or_none()
        if geofence is None:
            raise NotFoundError("Geofence not found", code="geofence_not_found")

        unique_ids = list(dict.fromkeys(vehicle_ids))
        for vid in unique_ids:
            vehicle = await self._vehicles.get_by_id(
                organization_id=organization_id,
                vehicle_id=vid,
            )
            if vehicle is None:
                raise NotFoundError("Vehicle not found in organization", code="vehicle_not_found")

        await self._db.execute(
            delete(GeofenceVehicle).where(
                GeofenceVehicle.organization_id == organization_id,
                GeofenceVehicle.geofence_id == geofence_id,
            )
        )
        for vid in unique_ids:
            self._db.add(
                GeofenceVehicle(
                    organization_id=organization_id,
                    geofence_id=geofence_id,
                    vehicle_id=vid,
                    last_state=GeofencePresenceState.UNKNOWN,
                )
            )

        await self._audit.record(
            action="geofence.vehicles_assigned",
            resource_type="geofence",
            resource_id=str(geofence.id),
            organization_id=organization_id,
            actor_user_id=actor.id,
            metadata={"vehicle_count": len(unique_ids)},
            ip_address=ip_address,
        )
        await self._db.flush()
        await self._db.refresh(geofence)
        response = _to_response(geofence)
        await self._db.commit()
        return response


async def evaluate_position_for_geofences_and_alerts(
    db: AsyncSession,
    organization_id: uuid.UUID,
    vehicle_id: uuid.UUID | None,
    event: TenantPositionEvent,
) -> None:
    """Real-time post-ingest hook evaluating geofence transitions and speed thresholds."""
    pos = event.position
    if not pos.valid or vehicle_id is None:
        return

    settings = get_settings()
    alert_service = AlertService(db)

    # 1. Speed threshold exceeded alert
    if pos.speed_kmh > settings.alert_speed_threshold_kmh:
        await alert_service.create_alert_if_not_suppressed(
            organization_id=organization_id,
            vehicle_id=vehicle_id,
            gps_device_id=event.gps_device_id,
            alert_type=AlertType.SPEED_THRESHOLD,
            severity=AlertSeverity.WARNING,
            title=f"Speed threshold exceeded ({pos.speed_kmh:.1f} km/h)",
            description=(
                f"Vehicle exceeded configured threshold of "
                f"{settings.alert_speed_threshold_kmh:.0f} km/h."
            ),
            event_time=pos.gps_time,
            metadata={"speed_kmh": pos.speed_kmh, "lat": pos.latitude, "lon": pos.longitude},
        )

    # 2. Geofence entry / exit evaluation with hysteresis & state transition tracking
    links = (
        (
            await db.execute(
                select(GeofenceVehicle)
                .join(Geofence, Geofence.id == GeofenceVehicle.geofence_id)
                .where(
                    GeofenceVehicle.organization_id == organization_id,
                    GeofenceVehicle.vehicle_id == vehicle_id,
                    Geofence.status == GeofenceStatus.ACTIVE,
                )
            )
        )
        .scalars()
        .all()
    )
    for link in links:
        geofence = (
            await db.execute(
                select(Geofence).where(
                    Geofence.organization_id == organization_id,
                    Geofence.id == link.geofence_id,
                )
            )
        ).scalar_one_or_none()
        if geofence is None:
            continue

        is_inside = evaluate_geofence_membership(
            geofence,
            lat=pos.latitude,
            lon=pos.longitude,
            previous_state=link.last_state,
            hysteresis_m=settings.geofence_exit_hysteresis_m,
        )
        new_state = GeofencePresenceState.INSIDE if is_inside else GeofencePresenceState.OUTSIDE

        if link.last_state == GeofencePresenceState.UNKNOWN:
            link.last_state = new_state
            link.last_transition_at = pos.gps_time
            continue

        if new_state != link.last_state:
            link.last_state = new_state
            link.last_transition_at = pos.gps_time
            is_entry = new_state == GeofencePresenceState.INSIDE
            await alert_service.create_alert_if_not_suppressed(
                organization_id=organization_id,
                vehicle_id=vehicle_id,
                gps_device_id=event.gps_device_id,
                geofence_id=geofence.id,
                alert_type=AlertType.GEOFENCE_ENTRY if is_entry else AlertType.GEOFENCE_EXIT,
                severity=AlertSeverity.INFO if is_entry else AlertSeverity.WARNING,
                title=f"Geofence {'entry' if is_entry else 'exit'}: {geofence.name}",
                description=(
                    f"Vehicle {'entered' if is_entry else 'exited'} geofence '{geofence.name}'."
                ),
                event_time=pos.gps_time,
                metadata={
                    "geofence_name": geofence.name,
                    "lat": pos.latitude,
                    "lon": pos.longitude,
                },
            )
