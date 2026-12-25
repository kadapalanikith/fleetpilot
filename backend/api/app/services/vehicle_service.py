import uuid

from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import ConflictError, NotFoundError
from app.models.enums import VehicleStatus, VehicleType
from app.models.user import User
from app.repositories.driver_repo import DriverRepository
from app.repositories.vehicle_repo import VehicleRepository
from app.schemas.fleet import (
    VehicleCreateRequest,
    VehicleResponse,
    VehicleUpdateRequest,
)
from app.services.audit_service import AuditService


class VehicleService:
    def __init__(self, db: AsyncSession) -> None:
        self._db = db
        self._repo = VehicleRepository(db)
        self._drivers = DriverRepository(db)
        self._audit = AuditService(db)

    async def create_vehicle(
        self,
        *,
        organization_id: uuid.UUID,
        actor: User,
        payload: VehicleCreateRequest,
        ip_address: str | None = None,
    ) -> VehicleResponse:
        try:
            vehicle = await self._repo.create(
                organization_id=organization_id,
                registration_number=payload.registration_number,
                name=payload.name,
                vehicle_type=payload.vehicle_type,
                manufacturer=payload.manufacturer,
                model=payload.model,
                manufacturing_year=payload.manufacturing_year,
                fuel_type=payload.fuel_type,
            )
        except IntegrityError as exc:
            await self._db.rollback()
            raise ConflictError(
                "A vehicle with this registration number already exists in the organization",
                code="vehicle_registration_exists",
            ) from exc

        await self._audit.record(
            action="vehicle.created",
            resource_type="vehicle",
            resource_id=str(vehicle.id),
            organization_id=organization_id,
            actor_user_id=actor.id,
            metadata={"registration_number": vehicle.registration_number},
            ip_address=ip_address,
        )
        await self._db.flush()
        loaded = await self._repo.get_by_id(organization_id=organization_id, vehicle_id=vehicle.id)
        response = VehicleResponse.model_validate(loaded)
        await self._db.commit()
        return response

    async def list_vehicles(
        self,
        *,
        organization_id: uuid.UUID,
        search: str | None = None,
        status: VehicleStatus | None = None,
        vehicle_type: VehicleType | None = None,
        limit: int = 100,
        offset: int = 0,
    ) -> list[VehicleResponse]:
        vehicles = await self._repo.list_by_org(
            organization_id=organization_id,
            search=search,
            status=status,
            vehicle_type=vehicle_type,
            limit=limit,
            offset=offset,
        )
        return [VehicleResponse.model_validate(v) for v in vehicles]

    async def get_vehicle(
        self,
        *,
        organization_id: uuid.UUID,
        vehicle_id: uuid.UUID,
    ) -> VehicleResponse:
        vehicle = await self._repo.get_by_id(organization_id=organization_id, vehicle_id=vehicle_id)
        if vehicle is None:
            raise NotFoundError("Vehicle not found", code="vehicle_not_found")
        return VehicleResponse.model_validate(vehicle)

    async def update_vehicle(
        self,
        *,
        organization_id: uuid.UUID,
        vehicle_id: uuid.UUID,
        actor: User,
        payload: VehicleUpdateRequest,
        ip_address: str | None = None,
    ) -> VehicleResponse:
        vehicle = await self._repo.get_by_id(organization_id=organization_id, vehicle_id=vehicle_id)
        if vehicle is None:
            raise NotFoundError("Vehicle not found", code="vehicle_not_found")

        fields_set = payload.model_fields_set
        if payload.registration_number is not None:
            vehicle.registration_number = payload.registration_number.strip().upper()
        if payload.name is not None:
            vehicle.name = payload.name.strip()
        if payload.vehicle_type is not None:
            vehicle.vehicle_type = payload.vehicle_type
        if "manufacturer" in fields_set:
            vehicle.manufacturer = payload.manufacturer
        if "model" in fields_set:
            vehicle.model = payload.model
        if "manufacturing_year" in fields_set:
            vehicle.manufacturing_year = payload.manufacturing_year
        if payload.fuel_type is not None:
            vehicle.fuel_type = payload.fuel_type
        if payload.status is not None:
            vehicle.status = payload.status
        if "assigned_driver_id" in fields_set:
            if payload.assigned_driver_id is not None:
                driver = await self._drivers.get_by_id(
                    organization_id=organization_id,
                    driver_id=payload.assigned_driver_id,
                )
                if driver is None:
                    raise NotFoundError("Driver not found in organization", code="driver_not_found")
                existing = await self._repo.get_by_driver_id(
                    organization_id=organization_id,
                    driver_id=driver.id,
                )
                if existing is not None and existing.id != vehicle.id:
                    existing.assigned_driver_id = None
                    await self._db.flush()
            vehicle.assigned_driver_id = payload.assigned_driver_id

        try:
            await self._audit.record(
                action="vehicle.updated",
                resource_type="vehicle",
                resource_id=str(vehicle.id),
                organization_id=organization_id,
                actor_user_id=actor.id,
                metadata={"status": vehicle.status.value},
                ip_address=ip_address,
            )
            await self._db.flush()
            await self._db.refresh(vehicle)
            loaded = await self._repo.get_by_id(
                organization_id=organization_id, vehicle_id=vehicle.id
            )
            response = VehicleResponse.model_validate(loaded)
            await self._db.commit()
            return response
        except IntegrityError as exc:
            await self._db.rollback()
            raise ConflictError(
                "Vehicle update conflicts with an existing registration number or assignment",
                code="vehicle_conflict",
            ) from exc

    async def archive_vehicle(
        self,
        *,
        organization_id: uuid.UUID,
        vehicle_id: uuid.UUID,
        actor: User,
        ip_address: str | None = None,
    ) -> VehicleResponse:
        vehicle = await self._repo.get_by_id(organization_id=organization_id, vehicle_id=vehicle_id)
        if vehicle is None:
            raise NotFoundError("Vehicle not found", code="vehicle_not_found")

        vehicle.status = VehicleStatus.ARCHIVED
        vehicle.assigned_driver_id = None
        if vehicle.gps_device is not None:
            vehicle.gps_device.vehicle_id = None

        await self._audit.record(
            action="vehicle.archived",
            resource_type="vehicle",
            resource_id=str(vehicle.id),
            organization_id=organization_id,
            actor_user_id=actor.id,
            ip_address=ip_address,
        )
        await self._db.flush()
        await self._db.refresh(vehicle)
        loaded = await self._repo.get_by_id(organization_id=organization_id, vehicle_id=vehicle.id)
        response = VehicleResponse.model_validate(loaded)
        await self._db.commit()
        return response
