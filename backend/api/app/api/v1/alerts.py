import uuid

from fastapi import APIRouter, Depends, Query, Request
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dependencies import TenantContext, require_permission
from app.core.database import get_db
from app.core.permissions import Permission
from app.core.rate_limit import get_client_ip
from app.models.enums import AlertSeverity, AlertStatus, AlertType
from app.schemas.operations import AlertResponse
from app.services.alert_service import AlertService

router = APIRouter(
    prefix="/organizations/{organization_id}/alerts",
    tags=["alerts"],
)


@router.get(
    "",
    response_model=list[AlertResponse],
    summary="List operational alerts for the organization with optional filters",
)
async def list_alerts(
    alert_status: AlertStatus | None = Query(default=None, alias="status"),
    alert_type: AlertType | None = Query(default=None),
    severity: AlertSeverity | None = Query(default=None),
    vehicle_id: uuid.UUID | None = Query(default=None),
    limit: int = Query(default=100, ge=1, le=200),
    tenant: TenantContext = Depends(require_permission(Permission.ALERTS_READ)),
    db: AsyncSession = Depends(get_db),
) -> list[AlertResponse]:
    return await AlertService(db).list_alerts(
        organization_id=tenant.organization.id,
        status=alert_status,
        alert_type=alert_type,
        severity=severity,
        vehicle_id=vehicle_id,
        limit=limit,
    )


@router.post(
    "/{alert_id}/acknowledge",
    response_model=AlertResponse,
    summary="Acknowledge an operational alert",
)
async def acknowledge_alert(
    alert_id: uuid.UUID,
    request: Request,
    tenant: TenantContext = Depends(require_permission(Permission.ALERTS_MANAGE)),
    db: AsyncSession = Depends(get_db),
) -> AlertResponse:
    return await AlertService(db).acknowledge_alert(
        organization_id=tenant.organization.id,
        alert_id=alert_id,
        actor=tenant.user,
        ip_address=get_client_ip(request),
    )


@router.post(
    "/{alert_id}/resolve",
    response_model=AlertResponse,
    summary="Resolve an operational alert",
)
async def resolve_alert(
    alert_id: uuid.UUID,
    request: Request,
    tenant: TenantContext = Depends(require_permission(Permission.ALERTS_MANAGE)),
    db: AsyncSession = Depends(get_db),
) -> AlertResponse:
    return await AlertService(db).resolve_alert(
        organization_id=tenant.organization.id,
        alert_id=alert_id,
        actor=tenant.user,
        ip_address=get_client_ip(request),
    )
