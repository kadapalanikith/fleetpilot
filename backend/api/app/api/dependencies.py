import uuid
from collections.abc import Callable
from dataclasses import dataclass

from fastapi import Depends, Path, Request
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.database import get_db
from app.core.exceptions import AuthenticationError, AuthorizationError, NotFoundError
from app.core.permissions import Permission, resolve_permissions
from app.core.rls import set_rls_context
from app.core.security import decode_access_token
from app.models.enums import AccountStatus, MembershipStatus, OrganizationRole, OrganizationStatus
from app.models.membership import OrganizationMembership
from app.models.organization import Organization
from app.models.user import User
from app.repositories.organization_repo import OrganizationRepository
from app.repositories.user_repo import UserRepository


@dataclass(frozen=True)
class TenantContext:
    user: User
    organization: Organization
    membership: OrganizationMembership | None
    role: OrganizationRole | None
    permissions: frozenset[Permission]


def _extract_access_token(request: Request) -> str | None:
    auth_header = request.headers.get("Authorization")
    if auth_header:
        parts = auth_header.split(" ", 1)
        if len(parts) == 2 and parts[0].lower() == "bearer" and parts[1].strip():
            return parts[1].strip()
    settings = get_settings()
    cookie_token = request.cookies.get(settings.access_cookie_name)
    if cookie_token:
        return cookie_token
    return None


async def get_current_user(
    request: Request,
    db: AsyncSession = Depends(get_db),
) -> User:
    token = _extract_access_token(request)
    if not token:
        raise AuthenticationError("Authentication required", code="unauthorized")

    user_id = decode_access_token(token)
    user = await UserRepository(db).get_by_id(user_id)
    if user is None:
        raise AuthenticationError("Invalid authentication credentials", code="unauthorized")
    if user.status != AccountStatus.ACTIVE:
        raise AuthorizationError("Account is not active", code="account_inactive")
    return user


async def get_optional_current_user(
    request: Request,
    db: AsyncSession = Depends(get_db),
) -> User | None:
    token = _extract_access_token(request)
    if not token:
        return None
    try:
        user_id = decode_access_token(token)
    except AuthenticationError:
        return None
    return await UserRepository(db).get_by_id(user_id)


async def get_tenant_context(
    organization_id: uuid.UUID = Path(..., description="Target organization UUID"),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> TenantContext:
    org_repo = OrganizationRepository(db)

    if current_user.is_platform_super_admin:
        organization = await org_repo.get_by_id(organization_id)
        if organization is None:
            raise NotFoundError("Organization not found", code="organization_not_found")
        membership = await org_repo.get_membership_for_user(
            organization_id=organization_id,
            user_id=current_user.id,
        )
        await set_rls_context(
            db,
            organization_id=organization.id,
            user_id=current_user.id,
            is_platform_super_admin=True,
        )
        return TenantContext(
            user=current_user,
            organization=organization,
            membership=membership,
            role=membership.role if membership else None,
            permissions=resolve_permissions(True, membership.role if membership else None),
        )

    membership = await org_repo.get_membership_for_user(
        organization_id=organization_id,
        user_id=current_user.id,
    )
    if membership is None or membership.status != MembershipStatus.ACTIVE:
        raise AuthorizationError(
            "You do not have access to this organization",
            code="tenant_access_denied",
        )

    organization = membership.organization
    if organization.status != OrganizationStatus.ACTIVE:
        raise AuthorizationError(
            "Organization is not active",
            code="organization_inactive",
        )

    await set_rls_context(
        db,
        organization_id=organization.id,
        user_id=current_user.id,
        is_platform_super_admin=False,
    )
    return TenantContext(
        user=current_user,
        organization=organization,
        membership=membership,
        role=membership.role,
        permissions=resolve_permissions(False, membership.role),
    )


def require_permission(permission: Permission) -> Callable[..., TenantContext]:
    async def _dependency(
        tenant: TenantContext = Depends(get_tenant_context),
    ) -> TenantContext:
        if permission not in tenant.permissions:
            raise AuthorizationError(
                f"Missing required permission: {permission.value}",
                code="insufficient_permissions",
            )
        return tenant

    return _dependency
