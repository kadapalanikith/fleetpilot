import uuid
from datetime import UTC, datetime, timedelta

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.driver import Driver
from app.models.enums import (
    DeviceSyncStatus,
    DriverEmploymentStatus,
    VehicleStatus,
)
from app.models.gps_device import GpsDevice
from app.models.vehicle import Vehicle
from app.schemas.fleet import FleetOverviewResponse

RECENT_GPS_WINDOW_MINUTES = 15


class FleetService:
    def __init__(self, db: AsyncSession) -> None:
        self._db = db

    async def get_overview(self, *, organization_id: uuid.UUID) -> FleetOverviewResponse:
        recent_cutoff = datetime.now(UTC) - timedelta(minutes=RECENT_GPS_WINDOW_MINUTES)

        total_vehicles = int(
            (
                await self._db.execute(
                    select(func.count(Vehicle.id)).where(
                        Vehicle.organization_id == organization_id,
                        Vehicle.status != VehicleStatus.ARCHIVED,
                    )
                )
            ).scalar_one()
        )
        active_vehicles = int(
            (
                await self._db.execute(
                    select(func.count(Vehicle.id)).where(
                        Vehicle.organization_id == organization_id,
                        Vehicle.status == VehicleStatus.ACTIVE,
                    )
                )
            ).scalar_one()
        )
        inactive_vehicles = total_vehicles - active_vehicles

        assigned_vehicles = int(
            (
                await self._db.execute(
                    select(func.count(Vehicle.id)).where(
                        Vehicle.organization_id == organization_id,
                        Vehicle.status != VehicleStatus.ARCHIVED,
                        Vehicle.assigned_driver_id.is_not(None),
                    )
                )
            ).scalar_one()
        )
        unassigned_vehicles = total_vehicles - assigned_vehicles

        vehicles_with_recent_gps = int(
            (
                await self._db.execute(
                    select(func.count(GpsDevice.id)).where(
                        GpsDevice.organization_id == organization_id,
                        GpsDevice.vehicle_id.is_not(None),
                        GpsDevice.last_communication_at >= recent_cutoff,
                    )
                )
            ).scalar_one()
        )
        vehicles_without_recent_gps = max(0, total_vehicles - vehicles_with_recent_gps)

        total_drivers = int(
            (
                await self._db.execute(
                    select(func.count(Driver.id)).where(
                        Driver.organization_id == organization_id,
                        Driver.employment_status != DriverEmploymentStatus.ARCHIVED,
                    )
                )
            ).scalar_one()
        )

        total_devices = int(
            (
                await self._db.execute(
                    select(func.count(GpsDevice.id)).where(
                        GpsDevice.organization_id == organization_id,
                    )
                )
            ).scalar_one()
        )
        synced_devices = int(
            (
                await self._db.execute(
                    select(func.count(GpsDevice.id)).where(
                        GpsDevice.organization_id == organization_id,
                        GpsDevice.sync_status == DeviceSyncStatus.SYNCED,
                    )
                )
            ).scalar_one()
        )

        return FleetOverviewResponse(
            total_vehicles=total_vehicles,
            active_vehicles=active_vehicles,
            inactive_vehicles=inactive_vehicles,
            vehicles_with_recent_gps=vehicles_with_recent_gps,
            vehicles_without_recent_gps=vehicles_without_recent_gps,
            total_drivers=total_drivers,
            assigned_vehicles=assigned_vehicles,
            unassigned_vehicles=unassigned_vehicles,
            total_devices=total_devices,
            synced_devices=synced_devices,
        )
