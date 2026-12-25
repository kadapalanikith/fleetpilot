from httpx import AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.enums import OrganizationStatus
from app.models.organization import Organization
from app.models.user import User


async def _register_user(
    client: AsyncClient,
    *,
    full_name: str,
    email: str,
    password: str,
) -> dict[str, str]:
    res = await client.post(
        "/api/v1/auth/register",
        json={"full_name": full_name, "email": email, "password": password},
    )
    assert res.status_code == 201
    data = res.json()
    return {
        "user_id": data["user"]["id"],
        "access_token": data["access_token"],
        "email": data["user"]["email"],
    }


def _auth_header(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


async def test_organization_onboarding_and_multi_org_membership(
    client: AsyncClient,
    strong_password: str,
) -> None:
    alice = await _register_user(
        client, full_name="Alice Admin", email="alice@alpha.com", password=strong_password
    )

    # Create first organization -> creator automatically becomes org_admin
    org_a_res = await client.post(
        "/api/v1/organizations",
        headers=_auth_header(alice["access_token"]),
        json={"name": "Alpha Logistics", "slug": "alpha-logistics"},
    )
    assert org_a_res.status_code == 201
    org_a = org_a_res.json()

    # Duplicate slug rejected
    dup_slug = await client.post(
        "/api/v1/organizations",
        headers=_auth_header(alice["access_token"]),
        json={"name": "Alpha Duplicate", "slug": "alpha-logistics"},
    )
    assert dup_slug.status_code == 409

    # Create second organization for same user -> supports multi-org users
    org_b_res = await client.post(
        "/api/v1/organizations",
        headers=_auth_header(alice["access_token"]),
        json={"name": "Alpha Cold Chain", "slug": "alpha-cold-chain"},
    )
    assert org_b_res.status_code == 201

    me_res = await client.get("/api/v1/auth/me", headers=_auth_header(alice["access_token"]))
    assert me_res.status_code == 200
    orgs = me_res.json()["organizations"]
    assert len(orgs) == 2
    assert all(o["role"] == "org_admin" for o in orgs)
    assert {o["slug"] for o in orgs} == {"alpha-logistics", "alpha-cold-chain"}

    orgs_list = await client.get(
        "/api/v1/organizations", headers=_auth_header(alice["access_token"])
    )
    assert orgs_list.status_code == 200
    assert len(orgs_list.json()) == 2

    # Org A detail accessible
    detail = await client.get(
        f"/api/v1/organizations/{org_a['id']}",
        headers=_auth_header(alice["access_token"]),
    )
    assert detail.status_code == 200
    assert detail.json()["slug"] == "alpha-logistics"


async def test_cross_tenant_isolation_between_two_organizations(
    client: AsyncClient,
    strong_password: str,
) -> None:
    """Prove via live API requests that Org A users cannot access Org B data and vice versa."""
    admin_a = await _register_user(
        client, full_name="Admin A", email="admin@orga.com", password=strong_password
    )
    driver_a = await _register_user(
        client, full_name="Driver A", email="driver@orga.com", password=strong_password
    )
    admin_b = await _register_user(
        client, full_name="Admin B", email="admin@orgb.com", password=strong_password
    )
    outsider = await _register_user(
        client, full_name="Outsider", email="outsider@none.com", password=strong_password
    )

    org_a = (
        await client.post(
            "/api/v1/organizations",
            headers=_auth_header(admin_a["access_token"]),
            json={"name": "Organization A", "slug": "org-a"},
        )
    ).json()
    org_b = (
        await client.post(
            "/api/v1/organizations",
            headers=_auth_header(admin_b["access_token"]),
            json={"name": "Organization B", "slug": "org-b"},
        )
    ).json()

    # Admin A adds Driver A to Org A
    member_a = (
        await client.post(
            f"/api/v1/organizations/{org_a['id']}/members",
            headers=_auth_header(admin_a["access_token"]),
            json={"email": driver_a["email"], "role": "driver"},
        )
    ).json()

    # 1. Admin A MUST NOT read Org B details
    assert (
        await client.get(
            f"/api/v1/organizations/{org_b['id']}",
            headers=_auth_header(admin_a["access_token"]),
        )
    ).status_code == 403

    # 2. Admin A MUST NOT list Org B members
    assert (
        await client.get(
            f"/api/v1/organizations/{org_b['id']}/members",
            headers=_auth_header(admin_a["access_token"]),
        )
    ).status_code == 403

    # 3. Admin A MUST NOT add a member into Org B
    assert (
        await client.post(
            f"/api/v1/organizations/{org_b['id']}/members",
            headers=_auth_header(admin_a["access_token"]),
            json={"email": outsider["email"], "role": "org_admin"},
        )
    ).status_code == 403

    # 4. Admin B MUST NOT access Org A or modify Org A's membership ID (IDOR test)
    assert (
        await client.get(
            f"/api/v1/organizations/{org_a['id']}",
            headers=_auth_header(admin_b["access_token"]),
        )
    ).status_code == 403
    assert (
        await client.patch(
            f"/api/v1/organizations/{org_a['id']}/members/{member_a['id']}",
            headers=_auth_header(admin_b["access_token"]),
            json={"role": "org_admin"},
        )
    ).status_code == 403

    # 5. Admin B trying to pass Org A's membership_id under Org B's URL -> 404 (tenant-scoped query)
    idor_cross_path = await client.patch(
        f"/api/v1/organizations/{org_b['id']}/members/{member_a['id']}",
        headers=_auth_header(admin_b["access_token"]),
        json={"role": "org_admin"},
    )
    assert idor_cross_path.status_code == 404

    # 6. Admin A's org list only contains Org A; Admin B's only contains Org B
    list_a = (
        await client.get("/api/v1/organizations", headers=_auth_header(admin_a["access_token"]))
    ).json()
    list_b = (
        await client.get("/api/v1/organizations", headers=_auth_header(admin_b["access_token"]))
    ).json()
    assert [o["id"] for o in list_a] == [org_a["id"]]
    assert [o["id"] for o in list_b] == [org_b["id"]]


async def test_role_based_access_control_enforcement(
    client: AsyncClient,
    db_session: AsyncSession,
    strong_password: str,
) -> None:
    org_admin = await _register_user(
        client, full_name="Org Admin", email="oa@rbac.com", password=strong_password
    )
    fleet_mgr = await _register_user(
        client, full_name="Fleet Manager", email="fm@rbac.com", password=strong_password
    )
    driver = await _register_user(
        client, full_name="Driver User", email="drv@rbac.com", password=strong_password
    )
    extra = await _register_user(
        client, full_name="Extra User", email="extra@rbac.com", password=strong_password
    )
    super_admin = await _register_user(
        client, full_name="Super Admin", email="super@fleetpilot.io", password=strong_password
    )

    # Promote super_admin in DB
    sa_user = (
        await db_session.execute(select(User).where(User.email == super_admin["email"]))
    ).scalar_one()
    sa_user.is_platform_super_admin = True
    await db_session.commit()

    org = (
        await client.post(
            "/api/v1/organizations",
            headers=_auth_header(org_admin["access_token"]),
            json={"name": "RBAC Fleet", "slug": "rbac-fleet"},
        )
    ).json()

    # Org Admin adds Fleet Manager & Driver
    fm_res = await client.post(
        f"/api/v1/organizations/{org['id']}/members",
        headers=_auth_header(org_admin["access_token"]),
        json={"email": fleet_mgr["email"], "role": "fleet_manager"},
    )
    assert fm_res.status_code == 201

    drv_res = await client.post(
        f"/api/v1/organizations/{org['id']}/members",
        headers=_auth_header(org_admin["access_token"]),
        json={"email": driver["email"], "role": "driver"},
    )
    assert drv_res.status_code == 201
    drv_membership_id = drv_res.json()["id"]

    # Driver: can read org (org:read), CANNOT list members (members:read), CANNOT add members
    assert (
        await client.get(
            f"/api/v1/organizations/{org['id']}",
            headers=_auth_header(driver["access_token"]),
        )
    ).status_code == 200
    assert (
        await client.get(
            f"/api/v1/organizations/{org['id']}/members",
            headers=_auth_header(driver["access_token"]),
        )
    ).status_code == 403
    assert (
        await client.post(
            f"/api/v1/organizations/{org['id']}/members",
            headers=_auth_header(driver["access_token"]),
            json={"email": extra["email"], "role": "driver"},
        )
    ).status_code == 403

    # Fleet Manager: can read org & list members, CANNOT add or modify members
    assert (
        await client.get(
            f"/api/v1/organizations/{org['id']}/members",
            headers=_auth_header(fleet_mgr["access_token"]),
        )
    ).status_code == 200
    assert (
        await client.post(
            f"/api/v1/organizations/{org['id']}/members",
            headers=_auth_header(fleet_mgr["access_token"]),
            json={"email": extra["email"], "role": "driver"},
        )
    ).status_code == 403

    # Org Admin: can promote Driver -> Fleet Manager
    promote = await client.patch(
        f"/api/v1/organizations/{org['id']}/members/{drv_membership_id}",
        headers=_auth_header(org_admin["access_token"]),
        json={"role": "fleet_manager"},
    )
    assert promote.status_code == 200
    assert promote.json()["role"] == "fleet_manager"

    # Platform Super Admin: can inspect organization & members
    sa_org = await client.get(
        f"/api/v1/organizations/{org['id']}",
        headers=_auth_header(super_admin["access_token"]),
    )
    assert sa_org.status_code == 200
    sa_members = await client.get(
        f"/api/v1/organizations/{org['id']}/members",
        headers=_auth_header(super_admin["access_token"]),
    )
    assert sa_members.status_code == 200
    assert len(sa_members.json()) == 3


async def test_suspended_membership_and_suspended_org_immediately_block_access(
    client: AsyncClient,
    db_session: AsyncSession,
    strong_password: str,
) -> None:
    admin = await _register_user(
        client, full_name="Org Owner", email="owner@suspend.com", password=strong_password
    )
    member = await _register_user(
        client, full_name="Fleet Member", email="member@suspend.com", password=strong_password
    )

    org = (
        await client.post(
            "/api/v1/organizations",
            headers=_auth_header(admin["access_token"]),
            json={"name": "Suspend Test Fleet", "slug": "suspend-test-fleet"},
        )
    ).json()

    membership = (
        await client.post(
            f"/api/v1/organizations/{org['id']}/members",
            headers=_auth_header(admin["access_token"]),
            json={"email": member["email"], "role": "fleet_manager"},
        )
    ).json()

    # Member initially has access
    assert (
        await client.get(
            f"/api/v1/organizations/{org['id']}",
            headers=_auth_header(member["access_token"]),
        )
    ).status_code == 200

    # Admin suspends membership -> access immediately denied
    suspend_res = await client.patch(
        f"/api/v1/organizations/{org['id']}/members/{membership['id']}",
        headers=_auth_header(admin["access_token"]),
        json={"status": "suspended"},
    )
    assert suspend_res.status_code == 200
    assert (
        await client.get(
            f"/api/v1/organizations/{org['id']}",
            headers=_auth_header(member["access_token"]),
        )
    ).status_code == 403

    # Suspending the organization blocks even its active org_admin
    db_org = (
        await db_session.execute(
            select(Organization).where(Organization.slug == "suspend-test-fleet")
        )
    ).scalar_one()
    db_org.status = OrganizationStatus.SUSPENDED
    await db_session.commit()

    blocked = await client.get(
        f"/api/v1/organizations/{org['id']}",
        headers=_auth_header(admin["access_token"]),
    )
    assert blocked.status_code == 403
    assert blocked.json()["error"]["code"] == "organization_inactive"
