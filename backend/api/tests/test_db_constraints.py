import pytest
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import hash_password
from app.models.enums import MembershipStatus, OrganizationRole
from app.models.membership import OrganizationMembership
from app.models.organization import Organization
from app.models.user import User


async def test_database_enforces_unique_user_email_constraint(
    db_session: AsyncSession,
    strong_password: str,
) -> None:
    pw_hash = hash_password(strong_password)
    db_session.add(User(full_name="One", email="unique@db.test", password_hash=pw_hash))
    await db_session.commit()

    db_session.add(User(full_name="Two", email="unique@db.test", password_hash=pw_hash))
    with pytest.raises(IntegrityError):
        await db_session.commit()
    await db_session.rollback()


async def test_database_enforces_unique_org_slug_and_unique_membership_constraint(
    db_session: AsyncSession,
    strong_password: str,
) -> None:
    user = User(
        full_name="Constraint Tester",
        email="constraint@db.test",
        password_hash=hash_password(strong_password),
    )
    org = Organization(name="Constraint Corp", slug="constraint-corp")
    db_session.add_all([user, org])
    await db_session.commit()
    user_id = user.id
    org_id = org.id

    # Duplicate slug must fail at DB level
    db_session.add(Organization(name="Other Corp", slug="constraint-corp"))
    with pytest.raises(IntegrityError):
        await db_session.commit()
    await db_session.rollback()

    # Duplicate (user_id, organization_id) membership must fail at DB level
    db_session.add(
        OrganizationMembership(
            user_id=user_id,
            organization_id=org_id,
            role=OrganizationRole.ORG_ADMIN,
            status=MembershipStatus.ACTIVE,
        )
    )
    await db_session.commit()

    db_session.add(
        OrganizationMembership(
            user_id=user_id,
            organization_id=org_id,
            role=OrganizationRole.DRIVER,
            status=MembershipStatus.ACTIVE,
        )
    )
    with pytest.raises(IntegrityError):
        await db_session.commit()
    await db_session.rollback()
