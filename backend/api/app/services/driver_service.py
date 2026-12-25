import uuid

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import NotFoundError
from app.models.driver import Driver
from app.models.enums import DriverEmploymentStatus
from app.models.user import User
from app.repositories.driver_repo import DriverRepository
from app.repositories.vehicle_repo import VehicleRepository
from app.schemas.fleet import (
    DriverCreateRequest,
    DriverResponse,
    DriverUpdateRequest,
)
from app.services.audit_service import AuditService


class DriverService:
    def __init__(self, db: AsyncSession) -> None:
        self._db = db
        self._repo = DriverRepository(db)
        self._vehicles = VehicleRepository(db)
        self._audit = AuditService(db)

    async def _to_response(
        self,
        *,
        organization_id: uuid.UUID,
        driver: Driver,
    ) -> DriverResponse:
        vehicle = await self._vehicles.get_by_driver_id(
            organization_id=organization_id,
            driver_id=driver.id,
        )
        return DriverResponse(
            id=driver.id,
            organization_id=driver.organization_id,
            full_name=driver.full_name,
            phone_number=driver.phone_number,
            email=driver.email,
            licence_number=driver.licence_number,
            licence_expiry_date=driver.licence_expiry_date,
            employment_status=driver.employment_status,
            assigned_vehicle_id=vehicle.id if vehicle else None,
            assigned_vehicle_registration=vehicle.registration_number if vehicle else None,
            created_at=driver.created_at,
            updated_at=driver.updated_at,
        )

    async def create_driver(
        self,
        *,
        organization_id: uuid.UUID,
        actor: User,
        payload: DriverCreateRequest,
        ip_address: str | None = None,
    ) -> DriverResponse:
        driver = await self._repo.create(
            organization_id=organization_id,
            full_name=payload.full_name,
            phone_number=payload.phone_number,
            email=str(payload.email).lower() if payload.email else None,
            licence_number=payload.licence_number,
            licence_expiry_date=payload.licence_expiry_date,
        )
        await self._audit.record(
            action="driver.created",
            resource_type="driver",
            resource_id=str(driver.id),
            organization_id=organization_id,
            actor_user_id=actor.id,
            ip_address=ip_address,
        )
        await self._db.flush()
        await self._db.refresh(driver)
        response = await self._to_response(organization_id=organization_id, driver=driver)
        await self._db.commit()
        return response

    async def list_drivers(
        self,
        *,
        organization_id: uuid.UUID,
        search: str | None = None,
        status: DriverEmploymentStatus | None = None,
        limit: int = 100,
        offset: int = 0,
    ) -> list[DriverResponse]:
        drivers = await self._repo.list_by_org(
            organization_id=organization_id,
            search=search,
            status=status,
            limit=limit,
            offset=offset,
        )
        return [
            await self._to_response(organization_id=organization_id, driver=d) for d in drivers
        ]

    async def get_driver(
        self,
        *,
        organization_id: uuid.UUID,
        driver_id: uuid.UUID,
    ) -> DriverResponse:
        driver = await self._repo.get_by_id(organization_id=organization_id, driver_id=driver_id)
        if driver is None:
            raise NotFoundError("Driver not found", code="driver_not_found")
        return await self._to_response(organization_id=organization_id, driver=driver)

    async def update_driver(
        self,
        *,
        organization_id: uuid.UUID,
        driver_id: uuid.UUID,
        actor: User,
        payload: DriverUpdateRequest,
        ip_address: str | None = None,
    ) -> DriverResponse:
        driver = await self._repo.get_by_id(organization_id=organization_id, driver_id=driver_id)
        if driver is None:
            raise NotFoundError("Driver not found", code="driver_not_found")

        fields_set = payload.model_fields_set
        if payload.full_name is not None:
            driver.full_name = payload.full_name.strip()
        if "phone_number" in fields_set:
            driver.phone_number = payload.phone_number
        if "email" in fields_set:
            driver.email = str(payload.email).lower() if payload.email else None
        if "licence_number" in fields_set:
            driver.licence_number = payload.licence_number
        if "licence_expiry_date" in fields_set:
            driver.licence_expiry_date = payload.licence_expiry_date
        if payload.employment_status is not None:
            driver.employment_status = payload.employment_status

        await self._audit.record(
            action="driver.updated",
            resource_type="driver",
            resource_id=str(driver.id),
            organization_id=organization_id,
            actor_user_id=actor.id,
            ip_address=ip_address,
        )
        await self._db.flush()
        await self._db.refresh(driver)
        response = await self._to_response(organization_id=organization_id, driver=driver)
        await self._db.commit()
        return response

    async def archive_driver(
        self,
        *,
        organization_id: uuid.UUID,
        driver_id: uuid.UUID,
        actor: User,
        ip_address: str | None = None,
    ) -> DriverResponse:
        driver = await self._repo.get_by_id(organization_id=organization_id, driver_id=driver_id)
        if driver is None:
            raise NotFoundError("Driver not found", code="driver_not_found")

        driver.employment_status = DriverEmploymentStatus.ARCHIVED
        assigned_vehicle = await self._vehicles.get_by_driver_id(
            organization_id=organization_id,
            driver_id=driver.id,
        )
        if assigned_vehicle is not None:
            assigned_vehicle.assigned_driver_id = None

        await self._audit.record(
            action="driver.archived",
            resource_type="driver",
            resource_id=str(driver.id),
            organization_id=organization_id,
            actor_user_id=actor.id,
            ip_address=ip_address,
        )
        await self._db.flush()
        await self._db.refresh(driver)
        response = await self._to_response(organization_id=organization_id, driver=driver)
        await self._db.commit()
        return response

    async def assign_vehicle(
        self,
        *,
        organization_id: uuid.UUID,
        driver_id: uuid.UUID,
        vehicle_id: uuid.UUID | None,
        actor: User,
        ip_address: str | None = None,
    ) -> DriverResponse:
        driver = await self._repo.get_by_id(organization_id=organization_id, driver_id=driver_id)
        if driver is None:
            raise NotFoundError("Driver not found", code="driver_not_found")

        current_vehicle = await self._vehicles.get_by_driver_id(
            organization_id=organization_id,
            driver_id=driver.id,
        )
        if current_vehicle is not None:
            current_vehicle.assigned_driver_id = None
            await self._db.flush()

        if vehicle_id is not None:
            target = await self._vehicles.get_by_id(
                organization_id=organization_id,
                vehicle_id=vehicle_id,
            )
            if target is None:
                raise NotFoundError("Vehicle not found in organization", code="vehicle_not_found")
            target.assigned_driver_id = driver.id

        await self._audit.record(
            action="driver.vehicle_assigned" if vehicle_id else "driver.vehicle_unassigned",
            resource_type="driver",
            resource_id=str(driver.id),
            organization_id=organization_id,
            actor_user_id=actor.id,
            metadata={"vehicle_id": str(vehicle_id) if vehicle_id else None},
            ip_address=ip_address,
        )
        await self._db.flush()
        response = await self._to_response(organization_id=organization_id, driver=driver)
        await self._db.commit()
        return response
