import uuid
from datetime import UTC, datetime, timedelta

from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.integrations.traccar.mapper import NormalizedPosition
from app.integrations.traccar.websocket import TenantPositionEvent
from app.services.tracking_service import (
    TrackingService,
    classify_freshness,
    classify_movement,
)
from app.services.ws_hub import tracking_ws_hub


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
        json={"full_name": "Track Admin", "email": email, "password": password},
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
            json={"registration_number": reg, "name": f"Truck {reg}"},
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


async def test_position_ingestion_deduplication_freshness_history_and_ws_isolation(
    client: AsyncClient,
    db_session: AsyncSession,
    strong_password: str,
) -> None:
    token_a, org_a, vehicle_a, device_a = await _setup_org_vehicle_device(
        client,
        email="track.a@acmefleet.com",
        org_slug="track-org-a",
        reg="TRK-101",
        unique_id="IMEI-TRK-A1",
        password=strong_password,
    )
    token_b, org_b, _vehicle_b, _device_b = await _setup_org_vehicle_device(
        client,
        email="track.b@acmefleet.com",
        org_slug="track-org-b",
        reg="TRK-202",
        unique_id="IMEI-TRK-B1",
        password=strong_password,
    )

    # Subscribe both Org A and Org B to the WebSocket hub to verify zero cross-tenant broadcast
    q_a = tracking_ws_hub.subscribe(uuid.UUID(org_a))
    q_b = tracking_ws_hub.subscribe(uuid.UUID(org_b))
    try:
        now = datetime.now(UTC)
        t1 = now - timedelta(seconds=60)
        t2 = now - timedelta(seconds=10)

        service = TrackingService(db_session)
        ev1 = TenantPositionEvent(
            organization_id=uuid.UUID(org_a),
            gps_device_id=uuid.UUID(device_a),
            device_name="Dev IMEI-TRK-A1",
            position=NormalizedPosition(
                traccar_position_id=1001,
                traccar_device_id=1,
                protocol="osmand",
                latitude=37.7749,
                longitude=-122.4194,
                altitude_m=10.0,
                speed_kmh=42.5,
                course_deg=90.0,
                valid=True,
                gps_time=t1,
                server_time=t1,
                attributes={"ignition": True},
            ),
        )
        ev2 = TenantPositionEvent(
            organization_id=uuid.UUID(org_a),
            gps_device_id=uuid.UUID(device_a),
            device_name="Dev IMEI-TRK-A1",
            position=NormalizedPosition(
                traccar_position_id=1002,
                traccar_device_id=1,
                protocol="osmand",
                latitude=37.7849,
                longitude=-122.4094,
                altitude_m=12.0,
                speed_kmh=0.0,  # Stopped, NOT offline!
                course_deg=90.0,
                valid=True,
                gps_time=t2,
                server_time=t2,
                attributes={"ignition": False},
            ),
        )

        # Ingest point 1, duplicate point 1 (must be ignored), then point 2
        assert await service.ingest_event(ev1) is True
        assert await service.ingest_event(ev1) is False
        assert await service.ingest_event(ev2) is True

        # Org A queue received broadcasts; Org B queue MUST remain completely empty
        assert not q_a.empty()
        assert q_b.empty()
    finally:
        tracking_ws_hub.unsubscribe(uuid.UUID(org_a), q_a)
        tracking_ws_hub.unsubscribe(uuid.UUID(org_b), q_b)

    # Live endpoint shows vehicle as "live" and "stopped" (distinguishing freshness from movement)
    live_a = (
        await client.get(
            f"/api/v1/organizations/{org_a}/tracking/live",
            headers={"Authorization": f"Bearer {token_a}"},
        )
    ).json()
    assert len(live_a) == 1
    assert live_a[0]["freshness"] == "live"
    assert live_a[0]["movement_status"] == "stopped"
    assert abs(live_a[0]["latitude"] - 37.7849) < 0.0001

    # History endpoint returns 2 deduplicated points and positive Haversine distance
    hist = (
        await client.get(
            f"/api/v1/organizations/{org_a}/tracking/vehicles/{vehicle_a}/history",
            headers={"Authorization": f"Bearer {token_a}"},
        )
    ).json()
    assert hist["point_count"] == 2
    assert hist["estimated_distance_km"] > 1.0

    # Cross-tenant history access blocked
    assert (
        await client.get(
            f"/api/v1/organizations/{org_a}/tracking/vehicles/{vehicle_a}/history",
            headers={"Authorization": f"Bearer {token_b}"},
        )
    ).status_code == 403
    assert (
        await client.get(
            f"/api/v1/organizations/{org_b}/tracking/vehicles/{vehicle_a}/history",
            headers={"Authorization": f"Bearer {token_b}"},
        )
    ).status_code == 404


def test_freshness_and_movement_classification_thresholds() -> None:
    now = datetime.now(UTC)
    assert classify_freshness(now - timedelta(seconds=30), now=now) == "live"
    assert classify_freshness(now - timedelta(minutes=5), now=now) == "delayed"
    assert classify_freshness(now - timedelta(minutes=30), now=now) == "stale"
    assert classify_freshness(now - timedelta(hours=3), now=now) == "offline"
    assert classify_freshness(None, now=now) == "offline"

    assert classify_movement("live", 25.0) == "moving"
    assert classify_movement("live", 0.0) == "stopped"
    assert classify_movement("stale", 25.0) == "unknown"
    assert classify_movement("offline", 0.0) == "unknown"
