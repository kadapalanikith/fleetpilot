from httpx import AsyncClient


async def _setup_org(
    client: AsyncClient,
    *,
    name: str,
    email: str,
    org_name: str,
    org_slug: str,
    password: str,
) -> tuple[str, str]:
    reg = await client.post(
        "/api/v1/auth/register",
        json={"full_name": name, "email": email, "password": password},
    )
    assert reg.status_code == 201
    token = reg.json()["access_token"]
    org = await client.post(
        "/api/v1/organizations",
        headers={"Authorization": f"Bearer {token}"},
        json={"name": org_name, "slug": org_slug},
    )
    assert org.status_code == 201
    return token, org.json()["id"]


async def test_fleet_vehicles_drivers_device_mapping_and_overview(
    client: AsyncClient,
    strong_password: str,
) -> None:
    token_a, org_a = await _setup_org(
        client,
        name="Fleet Admin A",
        email="fleet.a@acmefleet.com",
        org_name="Fleet A",
        org_slug="fleet-a",
        password=strong_password,
    )
    token_b, org_b = await _setup_org(
        client,
        name="Fleet Admin B",
        email="fleet.b@acmefleet.com",
        org_name="Fleet B",
        org_slug="fleet-b",
        password=strong_password,
    )
    headers_a = {"Authorization": f"Bearer {token_a}"}
    headers_b = {"Authorization": f"Bearer {token_b}"}

    # 1. Create vehicle in Org A
    v1_res = await client.post(
        f"/api/v1/organizations/{org_a}/vehicles",
        headers=headers_a,
        json={
            "registration_number": "ca-8899-tx",
            "name": "Delivery Van 01",
            "vehicle_type": "van",
            "manufacturer": "Ford",
            "model": "Transit",
            "manufacturing_year": 2024,
            "fuel_type": "diesel",
        },
    )
    assert v1_res.status_code == 201
    v1 = v1_res.json()
    assert v1["registration_number"] == "CA-8899-TX"

    # Duplicate registration in SAME org rejected (409)
    dup_same = await client.post(
        f"/api/v1/organizations/{org_a}/vehicles",
        headers=headers_a,
        json={"registration_number": "CA-8899-TX", "name": "Duplicate Van"},
    )
    assert dup_same.status_code == 409

    # Same registration in DIFFERENT org is allowed (org-scoped uniqueness)
    same_reg_other_org = await client.post(
        f"/api/v1/organizations/{org_b}/vehicles",
        headers=headers_b,
        json={"registration_number": "CA-8899-TX", "name": "Org B Van"},
    )
    assert same_reg_other_org.status_code == 201
    v_b = same_reg_other_org.json()

    # 2. Create driver in Org A and assign to v1
    d1 = (
        await client.post(
            f"/api/v1/organizations/{org_a}/drivers",
            headers=headers_a,
            json={
                "full_name": "Carlos Mendez",
                "phone_number": "+15550104444",
                "email": "carlos@acmefleet.com",
                "licence_number": "DL-998877",
                "licence_expiry_date": "2029-12-31",
            },
        )
    ).json()

    assign_drv = await client.post(
        f"/api/v1/organizations/{org_a}/drivers/{d1['id']}/assign-vehicle",
        headers=headers_a,
        json={"vehicle_id": v1["id"]},
    )
    assert assign_drv.status_code == 200
    assert assign_drv.json()["assigned_vehicle_id"] == v1["id"]

    # 3. Register GPS device and map to v1
    dev = (
        await client.post(
            f"/api/v1/organizations/{org_a}/devices",
            headers=headers_a,
            json={"name": "OBD-01", "unique_id": "IMEI-M4-0001"},
        )
    ).json()
    map_res = await client.post(
        f"/api/v1/organizations/{org_a}/devices/{dev['id']}/assign-vehicle",
        headers=headers_a,
        json={"vehicle_id": v1["id"]},
    )
    assert map_res.status_code == 200
    assert map_res.json()["vehicle_id"] == v1["id"]

    # Cross-tenant mapping attempt: Org A device cannot map to Org B vehicle
    cross_map = await client.post(
        f"/api/v1/organizations/{org_a}/devices/{dev['id']}/assign-vehicle",
        headers=headers_a,
        json={"vehicle_id": v_b["id"]},
    )
    assert cross_map.status_code == 404

    # Cross-tenant read attempt: Org B cannot read Org A's vehicle or driver
    assert (
        await client.get(f"/api/v1/organizations/{org_a}/vehicles/{v1['id']}", headers=headers_b)
    ).status_code == 403
    assert (
        await client.get(f"/api/v1/organizations/{org_b}/vehicles/{v1['id']}", headers=headers_b)
    ).status_code == 404

    # 4. Search & filter vehicles
    search_res = await client.get(
        f"/api/v1/organizations/{org_a}/vehicles",
        headers=headers_a,
        params={"search": "Transit", "vehicle_type": "van"},
    )
    assert search_res.status_code == 200
    assert len(search_res.json()) == 1
    assert search_res.json()[0]["assigned_driver"]["full_name"] == "Carlos Mendez"
    assert search_res.json()[0]["gps_device"]["unique_id"] == "IMEI-M4-0001"

    # 5. Fleet overview returns real DB metrics
    overview = (
        await client.get(f"/api/v1/organizations/{org_a}/fleet/overview", headers=headers_a)
    ).json()
    assert overview["total_vehicles"] == 1
    assert overview["active_vehicles"] == 1
    assert overview["assigned_vehicles"] == 1
    assert overview["unassigned_vehicles"] == 0
    assert overview["total_drivers"] == 1
    assert overview["total_devices"] == 1

    # 6. Archive vehicle cleanly detaches driver and GPS device
    archived = await client.delete(
        f"/api/v1/organizations/{org_a}/vehicles/{v1['id']}",
        headers=headers_a,
    )
    assert archived.status_code == 200
    assert archived.json()["status"] == "archived"
    assert archived.json()["assigned_driver_id"] is None
