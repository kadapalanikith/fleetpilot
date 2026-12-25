import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import joinedload

from app.models.enums import MembershipStatus, OrganizationRole
from app.models.membership import OrganizationMembership
from app.models.organization import Organization


class OrganizationRepository:
    """Repository enforcing explicit organization_id scoping on tenant-owned queries."""

    def __init__(self, db: AsyncSession) -> None:
        self._db = db

    async def get_by_id(self, organization_id: uuid.UUID) -> Organization | None:
        result = await self._db.execute(
            select(Organization).where(Organization.id == organization_id)
        )
        return result.scalar_one_or_none()

    async def get_by_slug(self, slug: str) -> Organization | None:
        result = await self._db.execute(
            select(Organization).where(Organization.slug == slug.strip().lower())
        )
        return result.scalar_one_or_none()

    async def create(
        self,
        *,
        name: str,
        slug: str,
        contact_email: str | None,
        contact_phone: str | None,
    ) -> Organization:
        org = Organization(
            name=name,
            slug=slug.strip().lower(),
            contact_email=contact_email,
            contact_phone=contact_phone,
        )
        self._db.add(org)
        await self._db.flush()
        return org

    async def create_membership(
        self,
        *,
        user_id: uuid.UUID,
        organization_id: uuid.UUID,
        role: OrganizationRole,
        status: MembershipStatus = MembershipStatus.ACTIVE,
    ) -> OrganizationMembership:
        membership = OrganizationMembership(
            user_id=user_id,
            organization_id=organization_id,
            role=role,
            status=status,
        )
        self._db.add(membership)
        await self._db.flush()
        return membership

    async def get_membership_for_user(
        self,
        *,
        organization_id: uuid.UUID,
        user_id: uuid.UUID,
    ) -> OrganizationMembership | None:
        result = await self._db.execute(
            select(OrganizationMembership)
            .options(joinedload(OrganizationMembership.organization))
            .where(
                OrganizationMembership.organization_id == organization_id,
                OrganizationMembership.user_id == user_id,
            )
        )
        return result.scalar_one_or_none()

    async def get_membership_by_id(
        self,
        *,
        organization_id: uuid.UUID,
        membership_id: uuid.UUID,
    ) -> OrganizationMembership | None:
        """Strictly scoped to organization_id to prevent IDOR across tenants."""
        result = await self._db.execute(
            select(OrganizationMembership)
            .options(joinedload(OrganizationMembership.user))
            .where(
                OrganizationMembership.organization_id == organization_id,
                OrganizationMembership.id == membership_id,
            )
        )
        return result.scalar_one_or_none()

    async def list_memberships_for_user(
        self,
        *,
        user_id: uuid.UUID,
    ) -> list[OrganizationMembership]:
        result = await self._db.execute(
            select(OrganizationMembership)
            .options(joinedload(OrganizationMembership.organization))
            .where(
                OrganizationMembership.user_id == user_id,
                OrganizationMembership.status == MembershipStatus.ACTIVE,
            )
            .order_by(OrganizationMembership.created_at.asc())
        )
        return list(result.scalars().all())

    async def list_members(
        self,
        *,
        organization_id: uuid.UUID,
    ) -> list[OrganizationMembership]:
        """Strictly scoped to organization_id."""
        result = await self._db.execute(
            select(OrganizationMembership)
            .options(joinedload(OrganizationMembership.user))
            .where(OrganizationMembership.organization_id == organization_id)
            .order_by(OrganizationMembership.created_at.asc())
        )
        return list(result.scalars().all())
