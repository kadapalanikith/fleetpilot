import uuid

from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import ConflictError, NotFoundError
from app.models.enums import MembershipStatus, OrganizationRole
from app.models.membership import OrganizationMembership
from app.models.organization import Organization
from app.models.user import User
from app.repositories.organization_repo import OrganizationRepository
from app.repositories.user_repo import UserRepository
from app.schemas.auth import OrganizationSummaryResponse
from app.schemas.organization import (
    OrganizationCreateRequest,
    OrganizationMemberCreateRequest,
    OrganizationMemberResponse,
    OrganizationMemberUpdateRequest,
    OrganizationResponse,
)
from app.services.audit_service import AuditService


def _to_member_response(membership: OrganizationMembership) -> OrganizationMemberResponse:
    return OrganizationMemberResponse(
        id=membership.id,
        user_id=membership.user_id,
        organization_id=membership.organization_id,
        full_name=membership.user.full_name,
        email=membership.user.email,
        phone_number=membership.user.phone_number,
        role=membership.role,
        status=membership.status,
        created_at=membership.created_at,
    )


class OrganizationService:
    def __init__(self, db: AsyncSession) -> None:
        self._db = db
        self._orgs = OrganizationRepository(db)
        self._users = UserRepository(db)
        self._audit = AuditService(db)

    async def create_organization(
        self,
        *,
        actor: User,
        payload: OrganizationCreateRequest,
        ip_address: str | None = None,
    ) -> OrganizationResponse:
        existing = await self._orgs.get_by_slug(payload.slug)
        if existing is not None:
            raise ConflictError("Organization slug is already taken", code="slug_exists")

        try:
            org = await self._orgs.create(
                name=payload.name,
                slug=payload.slug,
                contact_email=payload.contact_email or actor.email,
                contact_phone=payload.contact_phone or actor.phone_number,
            )
            membership = await self._orgs.create_membership(
                user_id=actor.id,
                organization_id=org.id,
                role=OrganizationRole.ORG_ADMIN,
                status=MembershipStatus.ACTIVE,
            )
        except IntegrityError as exc:
            await self._db.rollback()
            raise ConflictError("Organization slug is already taken", code="slug_exists") from exc

        await self._audit.record(
            action="organization.created",
            resource_type="organization",
            resource_id=str(org.id),
            organization_id=org.id,
            actor_user_id=actor.id,
            metadata={"slug": org.slug, "initial_admin_membership_id": str(membership.id)},
            ip_address=ip_address,
        )
        await self._db.commit()
        return OrganizationResponse.model_validate(org)

    async def list_user_organizations(self, *, user: User) -> list[OrganizationSummaryResponse]:
        memberships = await self._orgs.list_memberships_for_user(user_id=user.id)
        return [
            OrganizationSummaryResponse(
                id=m.organization.id,
                name=m.organization.name,
                slug=m.organization.slug,
                status=m.organization.status,
                role=m.role,
                membership_status=m.status,
            )
            for m in memberships
        ]

    async def get_organization(self, *, organization: Organization) -> OrganizationResponse:
        return OrganizationResponse.model_validate(organization)

    async def list_members(self, *, organization_id: uuid.UUID) -> list[OrganizationMemberResponse]:
        memberships = await self._orgs.list_members(organization_id=organization_id)
        return [_to_member_response(m) for m in memberships]

    async def add_member(
        self,
        *,
        organization_id: uuid.UUID,
        actor: User,
        payload: OrganizationMemberCreateRequest,
        ip_address: str | None = None,
    ) -> OrganizationMemberResponse:
        target_user = await self._users.get_by_email(payload.email)
        if target_user is None:
            raise NotFoundError("User not found for the specified email", code="user_not_found")

        existing = await self._orgs.get_membership_for_user(
            organization_id=organization_id,
            user_id=target_user.id,
        )
        if existing is not None:
            raise ConflictError(
                "User is already a member of this organization",
                code="membership_exists",
            )

        membership = await self._orgs.create_membership(
            user_id=target_user.id,
            organization_id=organization_id,
            role=payload.role,
            status=MembershipStatus.ACTIVE,
        )
        membership.user = target_user

        await self._audit.record(
            action="organization.member_added",
            resource_type="organization_membership",
            resource_id=str(membership.id),
            organization_id=organization_id,
            actor_user_id=actor.id,
            metadata={"target_user_id": str(target_user.id), "role": payload.role.value},
            ip_address=ip_address,
        )
        await self._db.commit()
        return _to_member_response(membership)

    async def update_member(
        self,
        *,
        organization_id: uuid.UUID,
        membership_id: uuid.UUID,
        actor: User,
        payload: OrganizationMemberUpdateRequest,
        ip_address: str | None = None,
    ) -> OrganizationMemberResponse:
        membership = await self._orgs.get_membership_by_id(
            organization_id=organization_id,
            membership_id=membership_id,
        )
        if membership is None:
            raise NotFoundError("Organization member not found", code="membership_not_found")

        changes: dict[str, dict[str, str]] = {}
        if payload.role is not None and payload.role != membership.role:
            changes["role"] = {"from": membership.role.value, "to": payload.role.value}
            membership.role = payload.role
        if payload.status is not None and payload.status != membership.status:
            changes["status"] = {"from": membership.status.value, "to": payload.status.value}
            membership.status = payload.status

        if changes:
            action = (
                "organization.member_role_changed"
                if "role" in changes
                else "organization.member_status_changed"
            )
            await self._audit.record(
                action=action,
                resource_type="organization_membership",
                resource_id=str(membership.id),
                organization_id=organization_id,
                actor_user_id=actor.id,
                metadata={"target_user_id": str(membership.user_id), "changes": changes},
                ip_address=ip_address,
            )
            await self._db.commit()

        return _to_member_response(membership)
