import uuid

from fastapi import APIRouter, Depends, Query, Request, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dependencies import TenantContext, require_permission
from app.core.database import get_db
from app.core.permissions import Permission
from app.core.rate_limit import get_client_ip
from app.models.enums import DeviceStatus
from app.schemas.gps_device import (
    GpsDeviceAssignVehicleRequest,
    GpsDeviceCreateRequest,
    GpsDeviceResponse,
    GpsDeviceUpdateRequest,
)
from app.services.gps_device_service import GpsDeviceService

router = APIRouter(
    prefix="/organizations/{organization_id}/devices",
    tags=["gps-devices"],
)


@router.post(
    "",
    response_model=GpsDeviceResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Register a GPS device in the organization and synchronize with Traccar",
)
async def register_device(
    payload: GpsDeviceCreateRequest,
    request: Request,
    tenant: TenantContext = Depends(require_permission(Permission.DEVICES_MANAGE)),
    db: AsyncSession = Depends(get_db),
) -> GpsDeviceResponse:
    service = GpsDeviceService(db)
    return await service.register_device(
        organization_id=tenant.organization.id,
        actor=tenant.user,
        payload=payload,
        ip_address=get_client_ip(request),
    )


@router.get(
    "",
    response_model=list[GpsDeviceResponse],
    summary="List GPS devices owned by the organization",
)
async def list_devices(
    device_status: DeviceStatus | None = Query(default=None, alias="status"),
    tenant: TenantContext = Depends(require_permission(Permission.DEVICES_READ)),
    db: AsyncSession = Depends(get_db),
) -> list[GpsDeviceResponse]:
    service = GpsDeviceService(db)
    return await service.list_devices(
        organization_id=tenant.organization.id,
        status=device_status,
    )


@router.get(
    "/{device_id}",
    response_model=GpsDeviceResponse,
    summary="Get a single GPS device owned by the organization",
)
async def get_device(
    device_id: uuid.UUID,
    tenant: TenantContext = Depends(require_permission(Permission.DEVICES_READ)),
    db: AsyncSession = Depends(get_db),
) -> GpsDeviceResponse:
    service = GpsDeviceService(db)
    return await service.get_device(
        organization_id=tenant.organization.id,
        device_id=device_id,
    )


@router.patch(
    "/{device_id}",
    response_model=GpsDeviceResponse,
    summary="Update or activate/deactivate a GPS device and sync with Traccar",
)
async def update_device(
    device_id: uuid.UUID,
    payload: GpsDeviceUpdateRequest,
    request: Request,
    tenant: TenantContext = Depends(require_permission(Permission.DEVICES_MANAGE)),
    db: AsyncSession = Depends(get_db),
) -> GpsDeviceResponse:
    service = GpsDeviceService(db)
    return await service.update_device(
        organization_id=tenant.organization.id,
        device_id=device_id,
        actor=tenant.user,
        payload=payload,
        ip_address=get_client_ip(request),
    )


@router.post(
    "/{device_id}/sync",
    response_model=GpsDeviceResponse,
    summary="Idempotently synchronize a GPS device with Traccar",
)
async def sync_device(
    device_id: uuid.UUID,
    request: Request,
    tenant: TenantContext = Depends(require_permission(Permission.DEVICES_MANAGE)),
    db: AsyncSession = Depends(get_db),
) -> GpsDeviceResponse:
    service = GpsDeviceService(db)
    return await service.sync_device(
        organization_id=tenant.organization.id,
        device_id=device_id,
        actor=tenant.user,
        ip_address=get_client_ip(request),
    )


@router.post(
    "/{device_id}/assign-vehicle",
    response_model=GpsDeviceResponse,
    summary="Map or unmap a GPS device to a vehicle in the same organization",
)
async def assign_device_to_vehicle(
    device_id: uuid.UUID,
    payload: GpsDeviceAssignVehicleRequest,
    request: Request,
    tenant: TenantContext = Depends(require_permission(Permission.DEVICES_MANAGE)),
    db: AsyncSession = Depends(get_db),
) -> GpsDeviceResponse:
    service = GpsDeviceService(db)
    return await service.assign_vehicle(
        organization_id=tenant.organization.id,
        device_id=device_id,
        vehicle_id=payload.vehicle_id,
        actor=tenant.user,
        ip_address=get_client_ip(request),
    )
