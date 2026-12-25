import pytest
from sqlalchemy import select, text
from sqlalchemy.exc import ProgrammingError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.rls import set_rls_context
from app.models.gps_device import GpsDevice
from app.models.organization import Organization


async def test_runtime_role_is_restricted_non_superuser_without_bypassrls(
    db_session: AsyncSession,
) -> None:
    row = (
        await db_session.execute(
            text(
                "SELECT current_user, rolsuper, rolbypassrls "
                "FROM pg_roles WHERE rolname = current_user"
            )
        )
    ).one()
    assert row[0] == "fleetpilot_app"
    assert row[1] is False, "Runtime DB role must NOT be a superuser"
    assert row[2] is False, "Runtime DB role must NOT have BYPASSRLS"


async def test_rls_enforces_tenant_isolation_reads_writes_and_no_pool_leakage(
    db_session: AsyncSession,
) -> None:
    org_a = Organization(name="RLS Org A", slug="rls-org-a")
    org_b = Organization(name="RLS Org B", slug="rls-org-b")
    db_session.add_all([org_a, org_b])
    await db_session.commit()
    org_a_id = org_a.id
    org_b_id = org_b.id

    # Insert Org A device with Org A RLS context
    await set_rls_context(db_session, organization_id=org_a_id)
    db_session.add(GpsDevice(organization_id=org_a_id, name="A-Tracker", unique_id="RLS-IMEI-A"))
    await db_session.commit()

    # Insert Org B device with Org B RLS context
    await set_rls_context(db_session, organization_id=org_b_id)
    db_session.add(GpsDevice(organization_id=org_b_id, name="B-Tracker", unique_id="RLS-IMEI-B"))
    await db_session.commit()

    # 1. New transaction with NO RLS context set -> must return 0 rows (proves no pool leakage)
    rows_no_ctx = (await db_session.execute(select(GpsDevice))).scalars().all()
    assert rows_no_ctx == []
    await db_session.rollback()

    # 2. With Org A context -> sees ONLY Org A device
    await set_rls_context(db_session, organization_id=org_a_id)
    rows_a = (await db_session.execute(select(GpsDevice))).scalars().all()
    assert [r.unique_id for r in rows_a] == ["RLS-IMEI-A"]

    # 3. Attempting to INSERT an Org B device while scoped to Org A MUST fail via RLS WITH CHECK
    db_session.add(
        GpsDevice(organization_id=org_b_id, name="Cross-Tenant-Inject", unique_id="RLS-INJECT")
    )
    with pytest.raises(ProgrammingError):
        await db_session.flush()
    await db_session.rollback()

    # 4. After rollback, next transaction has empty context again (no leakage)
    rows_after = (await db_session.execute(select(GpsDevice))).scalars().all()
    assert rows_after == []
