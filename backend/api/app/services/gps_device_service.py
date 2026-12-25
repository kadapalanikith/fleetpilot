import uuid

from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import ConflictError, NotFoundError
from app.integrations.traccar.service import TraccarSyncService
from app.models.enums import DeviceStatus
from app.models.user import User
from app.repositories.gps_device_repo import GpsDeviceRepository
from app.repositories.vehicle_repo import VehicleRepository
from app.schemas.gps_device import (
    GpsDeviceCreateRequest,
    GpsDeviceResponse,
    GpsDeviceUpdateRequest,
)
from app.services.audit_service import AuditService


class GpsDeviceService:
    def __init__(
        self,
        db: AsyncSession,
        *,
        traccar_sync: TraccarSyncService | None = None,
    ) -> None:
        self._db = db
        self._repo = GpsDeviceRepository(db)
        self._sync = traccar_sync or TraccarSyncService()
        self._audit = AuditService(db)

    async def register_device(
        self,
        *,
        organization_id: uuid.UUID,
        actor: User,
        payload: GpsDeviceCreateRequest,
        ip_address: str | None = None,
    ) -> GpsDeviceResponse:
        try:
            device = await self._repo.create(
                organization_id=organization_id,
                name=payload.name,
                unique_id=payload.unique_id,
                protocol=payload.protocol,
            )
        except IntegrityError as exc:
            await self._db.rollback()
            raise ConflictError(
                "A GPS device with this unique identifier is already registered",
                code="device_unique_id_exists",
            ) from exc

        await self._sync.sync_device(device)
        await self._audit.record(
            action="device.registered",
            resource_type="gps_device",
            resource_id=str(device.id),
            organization_id=organization_id,
            actor_user_id=actor.id,
            metadata={
                "unique_id": device.unique_id,
                "traccar_device_id": device.traccar_device_id,
                "sync_status": device.sync_status.value,
            },
            ip_address=ip_address,
        )
        try:
            await self._db.flush()
            await self._db.refresh(device)
            response = GpsDeviceResponse.model_validate(device)
            await self._db.commit()
        except IntegrityError as exc:
            await self._db.rollback()
            raise ConflictError(
                "Device mapping conflicts with an existing Traccar device",
                code="device_mapping_conflict",
            ) from exc
        return response

    async def list_devices(
        self,
        *,
        organization_id: uuid.UUID,
        status: DeviceStatus | None = None,
    ) -> list[GpsDeviceResponse]:
        devices = await self._repo.list_by_org(organization_id=organization_id, status=status)
        return [GpsDeviceResponse.model_validate(d) for d in devices]

    async def get_device(
        self,
        *,
        organization_id: uuid.UUID,
        device_id: uuid.UUID,
    ) -> GpsDeviceResponse:
        device = await self._repo.get_by_id(organization_id=organization_id, device_id=device_id)
        if device is None:
            raise NotFoundError("GPS device not found", code="device_not_found")
        return GpsDeviceResponse.model_validate(device)

    async def update_device(
        self,
        *,
        organization_id: uuid.UUID,
        device_id: uuid.UUID,
        actor: User,
        payload: GpsDeviceUpdateRequest,
        ip_address: str | None = None,
    ) -> GpsDeviceResponse:
        device = await self._repo.get_by_id(organization_id=organization_id, device_id=device_id)
        if device is None:
            raise NotFoundError("GPS device not found", code="device_not_found")

        if payload.name is not None:
            device.name = payload.name.strip()
        if payload.protocol is not None:
            device.protocol = payload.protocol.strip() or None
        if payload.status is not None:
            device.status = payload.status

        await self._sync.sync_device(device)
        await self._audit.record(
            action="device.updated",
            resource_type="gps_device",
            resource_id=str(device.id),
            organization_id=organization_id,
            actor_user_id=actor.id,
            metadata={"status": device.status.value, "sync_status": device.sync_status.value},
            ip_address=ip_address,
        )
        await self._db.flush()
        await self._db.refresh(device)
        response = GpsDeviceResponse.model_validate(device)
        await self._db.commit()
        return response

    async def sync_device(
        self,
        *,
        organization_id: uuid.UUID,
        device_id: uuid.UUID,
        actor: User,
        ip_address: str | None = None,
    ) -> GpsDeviceResponse:
        device = await self._repo.get_by_id(organization_id=organization_id, device_id=device_id)
        if device is None:
            raise NotFoundError("GPS device not found", code="device_not_found")

        await self._sync.sync_device(device)
        await self._audit.record(
            action="device.synced",
            resource_type="gps_device",
            resource_id=str(device.id),
            organization_id=organization_id,
            actor_user_id=actor.id,
            metadata={
                "traccar_device_id": device.traccar_device_id,
                "sync_status": device.sync_status.value,
            },
            ip_address=ip_address,
        )
        await self._db.flush()
        await self._db.refresh(device)
        response = GpsDeviceResponse.model_validate(device)
        await self._db.commit()
        return response

    async def assign_vehicle(
        self,
        *,
        organization_id: uuid.UUID,
        device_id: uuid.UUID,
        vehicle_id: uuid.UUID | None,
        actor: User,
        ip_address: str | None = None,
    ) -> GpsDeviceResponse:
        device = await self._repo.get_by_id(organization_id=organization_id, device_id=device_id)
        if device is None:
            raise NotFoundError("GPS device not found", code="device_not_found")

        if vehicle_id is not None:
            vehicle_repo = VehicleRepository(self._db)
            vehicle = await vehicle_repo.get_by_id(
                organization_id=organization_id,
                vehicle_id=vehicle_id,
            )
            if vehicle is None:
                raise NotFoundError("Vehicle not found in organization", code="vehicle_not_found")
            if vehicle.gps_device is not None and vehicle.gps_device.id != device.id:
                vehicle.gps_device.vehicle_id = None
                await self._db.flush()

        device.vehicle_id = vehicle_id
        await self._audit.record(
            action="device.mapped_to_vehicle" if vehicle_id else "device.unmapped_from_vehicle",
            resource_type="gps_device",
            resource_id=str(device.id),
            organization_id=organization_id,
            actor_user_id=actor.id,
            metadata={"vehicle_id": str(vehicle_id) if vehicle_id else None},
            ip_address=ip_address,
        )
        await self._db.flush()
        await self._db.refresh(device)
        response = GpsDeviceResponse.model_validate(device)
        await self._db.commit()
        return response
