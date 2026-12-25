from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dependencies import TenantContext, require_permission
from app.core.database import get_db
from app.core.permissions import Permission
from app.schemas.fleet import FleetOverviewResponse
from app.services.fleet_service import FleetService

router = APIRouter(
    prefix="/organizations/{organization_id}/fleet",
    tags=["fleet"],
)


@router.get(
    "/overview",
    response_model=FleetOverviewResponse,
    summary="Get real-time fleet summary metrics for the organization",
)
async def get_fleet_overview(
    tenant: TenantContext = Depends(require_permission(Permission.FLEET_READ)),
    db: AsyncSession = Depends(get_db),
) -> FleetOverviewResponse:
    return await FleetService(db).get_overview(organization_id=tenant.organization.id)
