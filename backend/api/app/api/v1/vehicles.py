import uuid

from fastapi import APIRouter, Depends, Query, Request, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dependencies import TenantContext, require_permission
from app.core.database import get_db
from app.core.permissions import Permission
from app.core.rate_limit import get_client_ip
from app.models.enums import VehicleStatus, VehicleType
from app.schemas.fleet import (
    VehicleCreateRequest,
    VehicleResponse,
    VehicleUpdateRequest,
)
from app.services.vehicle_service import VehicleService

router = APIRouter(
    prefix="/organizations/{organization_id}/vehicles",
    tags=["vehicles"],
)


@router.post(
    "",
    response_model=VehicleResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create a new vehicle in the organization",
)
async def create_vehicle(
    payload: VehicleCreateRequest,
    request: Request,
    tenant: TenantContext = Depends(require_permission(Permission.FLEET_MANAGE)),
    db: AsyncSession = Depends(get_db),
) -> VehicleResponse:
    return await VehicleService(db).create_vehicle(
        organization_id=tenant.organization.id,
        actor=tenant.user,
        payload=payload,
        ip_address=get_client_ip(request),
    )


@router.get(
    "",
    response_model=list[VehicleResponse],
    summary="List vehicles in the organization with optional search and filters",
)
async def list_vehicles(
    search: str | None = Query(default=None, max_length=100),
    vehicle_status: VehicleStatus | None = Query(default=None, alias="status"),
    vehicle_type: VehicleType | None = Query(default=None),
    limit: int = Query(default=100, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    tenant: TenantContext = Depends(require_permission(Permission.FLEET_READ)),
    db: AsyncSession = Depends(get_db),
) -> list[VehicleResponse]:
    return await VehicleService(db).list_vehicles(
        organization_id=tenant.organization.id,
        search=search,
        status=vehicle_status,
        vehicle_type=vehicle_type,
        limit=limit,
        offset=offset,
    )


@router.get(
    "/{vehicle_id}",
    response_model=VehicleResponse,
    summary="Get vehicle details",
)
async def get_vehicle(
    vehicle_id: uuid.UUID,
    tenant: TenantContext = Depends(require_permission(Permission.FLEET_READ)),
    db: AsyncSession = Depends(get_db),
) -> VehicleResponse:
    return await VehicleService(db).get_vehicle(
        organization_id=tenant.organization.id,
        vehicle_id=vehicle_id,
    )


@router.patch(
    "/{vehicle_id}",
    response_model=VehicleResponse,
    summary="Update a vehicle",
)
async def update_vehicle(
    vehicle_id: uuid.UUID,
    payload: VehicleUpdateRequest,
    request: Request,
    tenant: TenantContext = Depends(require_permission(Permission.FLEET_MANAGE)),
    db: AsyncSession = Depends(get_db),
) -> VehicleResponse:
    return await VehicleService(db).update_vehicle(
        organization_id=tenant.organization.id,
        vehicle_id=vehicle_id,
        actor=tenant.user,
        payload=payload,
        ip_address=get_client_ip(request),
    )


@router.delete(
    "/{vehicle_id}",
    response_model=VehicleResponse,
    summary="Archive a vehicle",
)
async def archive_vehicle(
    vehicle_id: uuid.UUID,
    request: Request,
    tenant: TenantContext = Depends(require_permission(Permission.FLEET_MANAGE)),
    db: AsyncSession = Depends(get_db),
) -> VehicleResponse:
    return await VehicleService(db).archive_vehicle(
        organization_id=tenant.organization.id,
        vehicle_id=vehicle_id,
        actor=tenant.user,
        ip_address=get_client_ip(request),
    )
