import uuid

from fastapi import APIRouter, Depends, Request, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dependencies import TenantContext, require_permission
from app.core.database import get_db
from app.core.permissions import Permission
from app.core.rate_limit import get_client_ip
from app.schemas.operations import (
    GeofenceAssignVehiclesRequest,
    GeofenceCreateRequest,
    GeofenceResponse,
    GeofenceUpdateRequest,
)
from app.services.geofence_service import GeofenceService

router = APIRouter(
    prefix="/organizations/{organization_id}/geofences",
    tags=["geofences"],
)


@router.post(
    "",
    response_model=GeofenceResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create a circular or polygon geofence",
)
async def create_geofence(
    payload: GeofenceCreateRequest,
    request: Request,
    tenant: TenantContext = Depends(require_permission(Permission.GEOFENCES_MANAGE)),
    db: AsyncSession = Depends(get_db),
) -> GeofenceResponse:
    return await GeofenceService(db).create_geofence(
        organization_id=tenant.organization.id,
        actor=tenant.user,
        payload=payload,
        ip_address=get_client_ip(request),
    )


@router.get(
    "",
    response_model=list[GeofenceResponse],
    summary="List active geofences in the organization",
)
async def list_geofences(
    tenant: TenantContext = Depends(require_permission(Permission.GEOFENCES_READ)),
    db: AsyncSession = Depends(get_db),
) -> list[GeofenceResponse]:
    return await GeofenceService(db).list_geofences(organization_id=tenant.organization.id)


@router.patch(
    "/{geofence_id}",
    response_model=GeofenceResponse,
    summary="Update a geofence",
)
async def update_geofence(
    geofence_id: uuid.UUID,
    payload: GeofenceUpdateRequest,
    request: Request,
    tenant: TenantContext = Depends(require_permission(Permission.GEOFENCES_MANAGE)),
    db: AsyncSession = Depends(get_db),
) -> GeofenceResponse:
    return await GeofenceService(db).update_geofence(
        organization_id=tenant.organization.id,
        geofence_id=geofence_id,
        actor=tenant.user,
        payload=payload,
        ip_address=get_client_ip(request),
    )


@router.delete(
    "/{geofence_id}",
    response_model=GeofenceResponse,
    summary="Archive a geofence",
)
async def archive_geofence(
    geofence_id: uuid.UUID,
    request: Request,
    tenant: TenantContext = Depends(require_permission(Permission.GEOFENCES_MANAGE)),
    db: AsyncSession = Depends(get_db),
) -> GeofenceResponse:
    return await GeofenceService(db).archive_geofence(
        organization_id=tenant.organization.id,
        geofence_id=geofence_id,
        actor=tenant.user,
        ip_address=get_client_ip(request),
    )


@router.post(
    "/{geofence_id}/vehicles",
    response_model=GeofenceResponse,
    summary="Assign vehicles to a geofence",
)
async def assign_geofence_vehicles(
    geofence_id: uuid.UUID,
    payload: GeofenceAssignVehiclesRequest,
    request: Request,
    tenant: TenantContext = Depends(require_permission(Permission.GEOFENCES_MANAGE)),
    db: AsyncSession = Depends(get_db),
) -> GeofenceResponse:
    return await GeofenceService(db).assign_vehicles(
        organization_id=tenant.organization.id,
        geofence_id=geofence_id,
        vehicle_ids=payload.vehicle_ids,
        actor=tenant.user,
        ip_address=get_client_ip(request),
    )
