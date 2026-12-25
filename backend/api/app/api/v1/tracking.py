import asyncio
import uuid
from datetime import UTC, datetime, timedelta

from fastapi import APIRouter, Depends, Query, WebSocket, WebSocketDisconnect
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dependencies import TenantContext, require_permission
from app.core.config import get_settings
from app.core.database import get_db, get_session_factory
from app.core.exceptions import AuthenticationError
from app.core.permissions import Permission, resolve_permissions
from app.core.security import decode_access_token
from app.models.enums import AccountStatus, MembershipStatus, OrganizationStatus
from app.repositories.organization_repo import OrganizationRepository
from app.repositories.user_repo import UserRepository
from app.schemas.tracking import LiveVehicleStatusResponse, VehicleHistoryResponse
from app.services.tracking_service import TrackingService
from app.services.ws_hub import tracking_ws_hub

router = APIRouter(
    prefix="/organizations/{organization_id}/tracking",
    tags=["tracking"],
)


@router.get(
    "/live",
    response_model=list[LiveVehicleStatusResponse],
    summary="Get current live position, freshness, and movement status for all org vehicles",
)
async def get_live_fleet(
    tenant: TenantContext = Depends(require_permission(Permission.TRACKING_READ)),
    db: AsyncSession = Depends(get_db),
) -> list[LiveVehicleStatusResponse]:
    return await TrackingService(db).get_live_fleet(organization_id=tenant.organization.id)


@router.get(
    "/vehicles/{vehicle_id}/history",
    response_model=VehicleHistoryResponse,
    summary="Get bounded historical GPS positions and estimated distance for a vehicle",
)
async def get_vehicle_history(
    vehicle_id: uuid.UUID,
    from_dt: datetime | None = Query(default=None, alias="from"),
    to_dt: datetime | None = Query(default=None, alias="to"),
    limit: int = Query(default=500, ge=1, le=1000),
    tenant: TenantContext = Depends(require_permission(Permission.TRACKING_READ)),
    db: AsyncSession = Depends(get_db),
) -> VehicleHistoryResponse:
    now = datetime.now(UTC)
    effective_to = to_dt or now
    effective_from = from_dt or (effective_to - timedelta(hours=24))
    return await TrackingService(db).get_vehicle_history(
        organization_id=tenant.organization.id,
        vehicle_id=vehicle_id,
        from_dt=effective_from,
        to_dt=effective_to,
        limit=limit,
    )


async def _authorize_ws(websocket: WebSocket, organization_id: uuid.UUID) -> bool:
    settings = get_settings()
    token = None
    auth_header = websocket.headers.get("authorization")
    if auth_header and auth_header.lower().startswith("bearer "):
        token = auth_header.split(" ", 1)[1].strip()
    if not token:
        token = websocket.cookies.get(settings.access_cookie_name)
    if not token:
        return False

    try:
        user_id = decode_access_token(token)
    except AuthenticationError:
        return False

    factory = get_session_factory()
    async with factory() as db:
        user = await UserRepository(db).get_by_id(user_id)
        if user is None or user.status != AccountStatus.ACTIVE:
            return False

        org_repo = OrganizationRepository(db)
        if user.is_platform_super_admin:
            org = await org_repo.get_by_id(organization_id)
            return org is not None

        membership = await org_repo.get_membership_for_user(
            organization_id=organization_id,
            user_id=user.id,
        )
        if membership is None or membership.status != MembershipStatus.ACTIVE:
            return False
        if membership.organization.status != OrganizationStatus.ACTIVE:
            return False
        perms = resolve_permissions(False, membership.role)
        return Permission.TRACKING_READ in perms


@router.websocket("/ws")
async def tracking_websocket(websocket: WebSocket, organization_id: uuid.UUID) -> None:
    authorized = await _authorize_ws(websocket, organization_id)
    if not authorized:
        await websocket.close(code=1008, reason="Unauthorized or forbidden")
        return

    await websocket.accept()
    queue = tracking_ws_hub.subscribe(organization_id)
    try:
        while True:
            try:
                message = await asyncio.wait_for(queue.get(), timeout=25.0)
                await websocket.send_json(message)
            except TimeoutError:
                await websocket.send_json({"type": "heartbeat"})
    except WebSocketDisconnect:
        pass
    finally:
        tracking_ws_hub.unsubscribe(organization_id, queue)
