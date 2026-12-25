import uuid

from fastapi import APIRouter, Depends, Query, Request, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dependencies import TenantContext, require_permission
from app.core.database import get_db
from app.core.permissions import Permission
from app.core.rate_limit import get_client_ip
from app.models.enums import DriverEmploymentStatus
from app.schemas.fleet import (
    DriverAssignVehicleRequest,
    DriverCreateRequest,
    DriverResponse,
    DriverUpdateRequest,
)
from app.services.driver_service import DriverService

router = APIRouter(
    prefix="/organizations/{organization_id}/drivers",
    tags=["drivers"],
)


@router.post(
    "",
    response_model=DriverResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create a new driver in the organization",
)
async def create_driver(
    payload: DriverCreateRequest,
    request: Request,
    tenant: TenantContext = Depends(require_permission(Permission.FLEET_MANAGE)),
    db: AsyncSession = Depends(get_db),
) -> DriverResponse:
    return await DriverService(db).create_driver(
        organization_id=tenant.organization.id,
        actor=tenant.user,
        payload=payload,
        ip_address=get_client_ip(request),
    )


@router.get(
    "",
    response_model=list[DriverResponse],
    summary="List drivers in the organization",
)
async def list_drivers(
    search: str | None = Query(default=None, max_length=100),
    employment_status: DriverEmploymentStatus | None = Query(default=None, alias="status"),
    limit: int = Query(default=100, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    tenant: TenantContext = Depends(require_permission(Permission.FLEET_READ)),
    db: AsyncSession = Depends(get_db),
) -> list[DriverResponse]:
    return await DriverService(db).list_drivers(
        organization_id=tenant.organization.id,
        search=search,
        status=employment_status,
        limit=limit,
        offset=offset,
    )


@router.get(
    "/{driver_id}",
    response_model=DriverResponse,
    summary="Get driver details",
)
async def get_driver(
    driver_id: uuid.UUID,
    tenant: TenantContext = Depends(require_permission(Permission.FLEET_READ)),
    db: AsyncSession = Depends(get_db),
) -> DriverResponse:
    return await DriverService(db).get_driver(
        organization_id=tenant.organization.id,
        driver_id=driver_id,
    )


@router.patch(
    "/{driver_id}",
    response_model=DriverResponse,
    summary="Update a driver",
)
async def update_driver(
    driver_id: uuid.UUID,
    payload: DriverUpdateRequest,
    request: Request,
    tenant: TenantContext = Depends(require_permission(Permission.FLEET_MANAGE)),
    db: AsyncSession = Depends(get_db),
) -> DriverResponse:
    return await DriverService(db).update_driver(
        organization_id=tenant.organization.id,
        driver_id=driver_id,
        actor=tenant.user,
        payload=payload,
        ip_address=get_client_ip(request),
    )


@router.delete(
    "/{driver_id}",
    response_model=DriverResponse,
    summary="Archive a driver",
)
async def archive_driver(
    driver_id: uuid.UUID,
    request: Request,
    tenant: TenantContext = Depends(require_permission(Permission.FLEET_MANAGE)),
    db: AsyncSession = Depends(get_db),
) -> DriverResponse:
    return await DriverService(db).archive_driver(
        organization_id=tenant.organization.id,
        driver_id=driver_id,
        actor=tenant.user,
        ip_address=get_client_ip(request),
    )


@router.post(
    "/{driver_id}/assign-vehicle",
    response_model=DriverResponse,
    summary="Assign or unassign a vehicle for a driver",
)
async def assign_driver_vehicle(
    driver_id: uuid.UUID,
    payload: DriverAssignVehicleRequest,
    request: Request,
    tenant: TenantContext = Depends(require_permission(Permission.FLEET_MANAGE)),
    db: AsyncSession = Depends(get_db),
) -> DriverResponse:
    return await DriverService(db).assign_vehicle(
        organization_id=tenant.organization.id,
        driver_id=driver_id,
        vehicle_id=payload.vehicle_id,
        actor=tenant.user,
        ip_address=get_client_ip(request),
    )
