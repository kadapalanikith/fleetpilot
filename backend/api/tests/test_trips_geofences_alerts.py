import uuid
from datetime import UTC, datetime, timedelta

from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.integrations.traccar.mapper import NormalizedPosition
from app.integrations.traccar.websocket import TenantPositionEvent
from app.services.geofence_service import evaluate_position_for_geofences_and_alerts
from app.services.tracking_service import TrackingService, register_post_ingest_hook


async def _setup_org_vehicle_device(
    client: AsyncClient,
    *,
    email: str,
    org_slug: str,
    reg: str,
    unique_id: str,
    password: str,
) -> tuple[str, str, str, str]:
    reg_res = await client.post(
        "/api/v1/auth/register",
        json={"full_name": "Ops Admin", "email": email, "password": password},
    )
    token = reg_res.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}
    org_id = (
        await client.post(
            "/api/v1/organizations",
            headers=headers,
            json={"name": org_slug, "slug": org_slug},
        )
    ).json()["id"]
    vehicle_id = (
        await client.post(
            f"/api/v1/organizations/{org_id}/vehicles",
            headers=headers,
            json={"registration_number": reg, "name": f"Vehicle {reg}"},
        )
    ).json()["id"]
    device_id = (
        await client.post(
            f"/api/v1/organizations/{org_id}/devices",
            headers=headers,
            json={"name": f"Dev {unique_id}", "unique_id": unique_id},
        )
    ).json()["id"]
    await client.post(
        f"/api/v1/organizations/{org_id}/devices/{device_id}/assign-vehicle",
        headers=headers,
        json={"vehicle_id": vehicle_id},
    )
    return token, org_id, vehicle_id, device_id


def _make_event(
    *,
    org_id: str,
    device_id: str,
    lat: float,
    lon: float,
    speed_kmh: float,
    gps_time: datetime,
) -> TenantPositionEvent:
    return TenantPositionEvent(
        organization_id=uuid.UUID(org_id),
        gps_device_id=uuid.UUID(device_id),
        device_name="TestDev",
        position=NormalizedPosition(
            traccar_position_id=None,
            traccar_device_id=1,
            protocol="osmand",
            latitude=lat,
            longitude=lon,
            altitude_m=10.0,
            speed_kmh=speed_kmh,
            course_deg=90.0,
            valid=True,
            gps_time=gps_time,
            server_time=gps_time,
            attributes={},
        ),
    )


async def test_trips_geofence_entry_exit_duplicate_suppression_and_alert_workflow(
    client: AsyncClient,
    db_session: AsyncSession,
    strong_password: str,
) -> None:
    register_post_ingest_hook(evaluate_position_for_geofences_and_alerts)

    token_a, org_a, vehicle_a, device_a = await _setup_org_vehicle_device(
        client,
        email="ops.a@acmefleet.com",
        org_slug="ops-org-a",
        reg="OPS-100",
        unique_id="IMEI-OPS-A1",
        password=strong_password,
    )
    token_b, org_b, _vehicle_b, _device_b = await _setup_org_vehicle_device(
        client,
        email="ops.b@acmefleet.com",
        org_slug="ops-org-b",
        reg="OPS-200",
        unique_id="IMEI-OPS-B1",
        password=strong_password,
    )
    headers_a = {"Authorization": f"Bearer {token_a}"}
    headers_b = {"Authorization": f"Bearer {token_b}"}

    # 1. Create circular geofence around San Francisco depot (radius 500m) and assign vehicle A
    gf = (
        await client.post(
            f"/api/v1/organizations/{org_a}/geofences",
            headers=headers_a,
            json={
                "name": "SF Central Depot",
                "geometry_type": "circle",
                "center_lat": 37.7749,
                "center_lon": -122.4194,
                "radius_m": 500.0,
            },
        )
    ).json()

    assign_gf = await client.post(
        f"/api/v1/organizations/{org_a}/geofences/{gf['id']}/vehicles",
        headers=headers_a,
        json={"vehicle_ids": [vehicle_a]},
    )
    assert assign_gf.status_code == 200
    assert assign_gf.json()["vehicle_ids"] == [vehicle_a]

    # 2. Ingest a controlled sequence of synthetic positions:
    #    p0: outside depot -> initializes state=outside (no alert)
    #    p1: inside depot -> triggers geofence_entry
    #    p2: still inside depot -> NO duplicate geofence_entry
    #    p3: far outside depot at 125 km/h -> triggers geofence_exit AND speed_threshold
    #    p4: stopped for >3 min -> ends trip cleanly
    t0 = datetime.now(UTC) - timedelta(minutes=20)
    tracking = TrackingService(db_session)
    points = [
        (37.7600, -122.4194, 45.0, t0),
        (37.7749, -122.4194, 50.0, t0 + timedelta(minutes=2)),
        (37.7750, -122.4193, 40.0, t0 + timedelta(minutes=3)),
        (37.7950, -122.4194, 125.0, t0 + timedelta(minutes=6)),
        (37.7950, -122.4194, 0.0, t0 + timedelta(minutes=7)),
        (37.7950, -122.4194, 0.0, t0 + timedelta(minutes=11)),
    ]
    for lat, lon, speed, ts in points:
        await tracking.ingest_event(
            _make_event(
                org_id=org_a,
                device_id=device_a,
                lat=lat,
                lon=lon,
                speed_kmh=speed,
                gps_time=ts,
            )
        )

    # 3. Verify alerts: exactly 1 geofence_entry, 1 geofence_exit, 1 speed_threshold
    alerts = (
        await client.get(f"/api/v1/organizations/{org_a}/alerts", headers=headers_a)
    ).json()
    alert_types = [a["alert_type"] for a in alerts]
    assert alert_types.count("geofence_entry") == 1
    assert alert_types.count("geofence_exit") == 1
    assert alert_types.count("speed_threshold") == 1

    # Acknowledge & resolve first alert
    first_alert_id = alerts[0]["id"]
    ack = await client.post(
        f"/api/v1/organizations/{org_a}/alerts/{first_alert_id}/acknowledge",
        headers=headers_a,
    )
    assert ack.status_code == 200
    assert ack.json()["status"] == "acknowledged"

    resolved = await client.post(
        f"/api/v1/organizations/{org_a}/alerts/{first_alert_id}/resolve",
        headers=headers_a,
    )
    assert resolved.status_code == 200
    assert resolved.json()["status"] == "resolved"

    # Cross-tenant isolation: Org B sees 0 alerts and cannot access Org A alerts
    assert (
        await client.get(f"/api/v1/organizations/{org_b}/alerts", headers=headers_b)
    ).json() == []
    assert (
        await client.post(
            f"/api/v1/organizations/{org_a}/alerts/{first_alert_id}/acknowledge",
            headers=headers_b,
        )
    ).status_code == 403

    # 4. Run trip detection & verify trip summary + route playback points
    detect_res = await client.post(
        f"/api/v1/organizations/{org_a}/trips/detect",
        headers=headers_a,
        json={
            "vehicle_id": vehicle_a,
            "from_time": (t0 - timedelta(minutes=1)).isoformat(),
            "to_time": (t0 + timedelta(minutes=15)).isoformat(),
        },
    )
    assert detect_res.status_code == 200
    trips = detect_res.json()
    assert len(trips) == 1
    trip = trips[0]
    assert trip["distance_km"] > 3.0
    assert trip["max_speed_kmh"] == 125.0
    assert trip["point_count"] == 6

    detail = (
        await client.get(
            f"/api/v1/organizations/{org_a}/trips/{trip['id']}",
            headers=headers_a,
        )
    ).json()
    assert len(detail["route_points"]) == 6

    # Cross-tenant trip isolation
    assert (
        await client.get(
            f"/api/v1/organizations/{org_b}/trips/{trip['id']}",
            headers=headers_b,
        )
    ).status_code == 404
