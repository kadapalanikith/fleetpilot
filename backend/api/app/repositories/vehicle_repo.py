import uuid

from sqlalchemy import or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import joinedload

from app.models.enums import VehicleStatus, VehicleType
from app.models.vehicle import Vehicle


class VehicleRepository:
    def __init__(self, db: AsyncSession) -> None:
        self._db = db

    async def get_by_id(
        self,
        *,
        organization_id: uuid.UUID,
        vehicle_id: uuid.UUID,
    ) -> Vehicle | None:
        result = await self._db.execute(
            select(Vehicle)
            .options(joinedload(Vehicle.assigned_driver), joinedload(Vehicle.gps_device))
            .where(Vehicle.organization_id == organization_id, Vehicle.id == vehicle_id)
        )
        return result.scalar_one_or_none()

    async def get_by_driver_id(
        self,
        *,
        organization_id: uuid.UUID,
        driver_id: uuid.UUID,
    ) -> Vehicle | None:
        result = await self._db.execute(
            select(Vehicle).where(
                Vehicle.organization_id == organization_id,
                Vehicle.assigned_driver_id == driver_id,
            )
        )
        return result.scalar_one_or_none()

    async def list_by_org(
        self,
        *,
        organization_id: uuid.UUID,
        search: str | None = None,
        status: VehicleStatus | None = None,
        vehicle_type: VehicleType | None = None,
        limit: int = 100,
        offset: int = 0,
    ) -> list[Vehicle]:
        stmt = (
            select(Vehicle)
            .options(joinedload(Vehicle.assigned_driver), joinedload(Vehicle.gps_device))
            .where(Vehicle.organization_id == organization_id)
        )
        if status is not None:
            stmt = stmt.where(Vehicle.status == status)
        else:
            stmt = stmt.where(Vehicle.status != VehicleStatus.ARCHIVED)
        if vehicle_type is not None:
            stmt = stmt.where(Vehicle.vehicle_type == vehicle_type)
        if search:
            pattern = f"%{search.strip()}%"
            stmt = stmt.where(
                or_(
                    Vehicle.name.ilike(pattern),
                    Vehicle.registration_number.ilike(pattern),
                    Vehicle.manufacturer.ilike(pattern),
                    Vehicle.model.ilike(pattern),
                )
            )
        stmt = stmt.order_by(Vehicle.created_at.desc()).limit(limit).offset(offset)
        result = await self._db.execute(stmt)
        return list(result.unique().scalars().all())

    async def create(
        self,
        *,
        organization_id: uuid.UUID,
        registration_number: str,
        name: str,
        vehicle_type: VehicleType,
        manufacturer: str | None,
        model: str | None,
        manufacturing_year: int | None,
        fuel_type: str,
    ) -> Vehicle:
        vehicle = Vehicle(
            organization_id=organization_id,
            registration_number=registration_number,
            name=name,
            vehicle_type=vehicle_type,
            manufacturer=manufacturer,
            model=model,
            manufacturing_year=manufacturing_year,
            fuel_type=fuel_type,
            status=VehicleStatus.ACTIVE,
        )
        self._db.add(vehicle)
        await self._db.flush()
        return vehicle
