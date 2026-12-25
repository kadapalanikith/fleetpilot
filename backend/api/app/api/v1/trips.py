import uuid
from datetime import datetime

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dependencies import TenantContext, require_permission
from app.core.database import get_db
from app.core.permissions import Permission
from app.schemas.operations import TripDetailResponse, TripDetectRequest, TripResponse
from app.services.trip_service import TripService

router = APIRouter(
    prefix="/organizations/{organization_id}/trips",
    tags=["trips"],
)


@router.get(
    "",
    response_model=list[TripResponse],
    summary="List trips in the organization with optional vehicle and date filters",
)
async def list_trips(
    vehicle_id: uuid.UUID | None = Query(default=None),
    from_time: datetime | None = Query(default=None, alias="from"),
    to_time: datetime | None = Query(default=None, alias="to"),
    limit: int = Query(default=100, ge=1, le=200),
    tenant: TenantContext = Depends(require_permission(Permission.TRIPS_READ)),
    db: AsyncSession = Depends(get_db),
) -> list[TripResponse]:
    return await TripService(db).list_trips(
        organization_id=tenant.organization.id,
        vehicle_id=vehicle_id,
        from_time=from_time,
        to_time=to_time,
        limit=limit,
    )


@router.post(
    "/detect",
    response_model=list[TripResponse],
    summary="Detect trips from valid historical positions for a vehicle and time window",
)
async def detect_trips(
    payload: TripDetectRequest,
    tenant: TenantContext = Depends(require_permission(Permission.FLEET_MANAGE)),
    db: AsyncSession = Depends(get_db),
) -> list[TripResponse]:
    return await TripService(db).detect_trips(
        organization_id=tenant.organization.id,
        vehicle_id=payload.vehicle_id,
        from_time=payload.from_time,
        to_time=payload.to_time,
    )


@router.get(
    "/{trip_id}",
    response_model=TripDetailResponse,
    summary="Get trip summary and ordered route playback points",
)
async def get_trip_detail(
    trip_id: uuid.UUID,
    tenant: TenantContext = Depends(require_permission(Permission.TRIPS_READ)),
    db: AsyncSession = Depends(get_db),
) -> TripDetailResponse:
    return await TripService(db).get_trip_detail(
        organization_id=tenant.organization.id,
        trip_id=trip_id,
    )
