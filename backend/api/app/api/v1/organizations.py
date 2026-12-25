import uuid

from fastapi import APIRouter, Depends, Request, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dependencies import TenantContext, get_current_user, require_permission
from app.core.database import get_db
from app.core.permissions import Permission
from app.core.rate_limit import get_client_ip
from app.models.user import User
from app.schemas.auth import OrganizationSummaryResponse
from app.schemas.organization import (
    OrganizationCreateRequest,
    OrganizationMemberCreateRequest,
    OrganizationMemberResponse,
    OrganizationMemberUpdateRequest,
    OrganizationResponse,
)
from app.services.organization_service import OrganizationService

router = APIRouter(prefix="/organizations", tags=["organizations"])


@router.post(
    "",
    response_model=OrganizationResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create a new organization and assign creator as Organization Admin",
)
async def create_organization(
    payload: OrganizationCreateRequest,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> OrganizationResponse:
    service = OrganizationService(db)
    return await service.create_organization(
        actor=current_user,
        payload=payload,
        ip_address=get_client_ip(request),
    )


@router.get(
    "",
    response_model=list[OrganizationSummaryResponse],
    summary="List organizations the authenticated user belongs to",
)
async def list_organizations(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> list[OrganizationSummaryResponse]:
    service = OrganizationService(db)
    return await service.list_user_organizations(user=current_user)


@router.get(
    "/{organization_id}",
    response_model=OrganizationResponse,
    summary="Get details for an organization the user is authorized to access",
)
async def get_organization(
    tenant: TenantContext = Depends(require_permission(Permission.ORG_READ)),
    db: AsyncSession = Depends(get_db),
) -> OrganizationResponse:
    service = OrganizationService(db)
    return await service.get_organization(organization=tenant.organization)


@router.get(
    "/{organization_id}/members",
    response_model=list[OrganizationMemberResponse],
    summary="List members of an organization (requires members:read permission)",
)
async def list_organization_members(
    tenant: TenantContext = Depends(require_permission(Permission.MEMBERS_READ)),
    db: AsyncSession = Depends(get_db),
) -> list[OrganizationMemberResponse]:
    service = OrganizationService(db)
    return await service.list_members(organization_id=tenant.organization.id)


@router.post(
    "/{organization_id}/members",
    response_model=OrganizationMemberResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Add an existing user to an organization (requires members:manage permission)",
)
async def add_organization_member(
    payload: OrganizationMemberCreateRequest,
    request: Request,
    tenant: TenantContext = Depends(require_permission(Permission.MEMBERS_MANAGE)),
    db: AsyncSession = Depends(get_db),
) -> OrganizationMemberResponse:
    service = OrganizationService(db)
    return await service.add_member(
        organization_id=tenant.organization.id,
        actor=tenant.user,
        payload=payload,
        ip_address=get_client_ip(request),
    )


@router.patch(
    "/{organization_id}/members/{membership_id}",
    response_model=OrganizationMemberResponse,
    summary="Update a member's role or status within the organization",
)
async def update_organization_member(
    membership_id: uuid.UUID,
    payload: OrganizationMemberUpdateRequest,
    request: Request,
    tenant: TenantContext = Depends(require_permission(Permission.MEMBERS_MANAGE)),
    db: AsyncSession = Depends(get_db),
) -> OrganizationMemberResponse:
    service = OrganizationService(db)
    return await service.update_member(
        organization_id=tenant.organization.id,
        membership_id=membership_id,
        actor=tenant.user,
        payload=payload,
        ip_address=get_client_ip(request),
    )
