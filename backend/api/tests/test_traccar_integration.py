import asyncio
import time
import uuid

import httpx
import pytest
from httpx import AsyncClient

from app.core.config import get_settings
from app.core.database import get_session_factory
from app.integrations.traccar.client import TraccarClient
from app.integrations.traccar.websocket import TenantPositionEvent, TraccarWebSocketListener


async def _register_and_create_org(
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


async def test_live_traccar_device_sync_osmand_position_and_websocket_stream(
    client: AsyncClient,
    strong_password: str,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """End-to-end M3 test against the live independent Traccar Docker service."""
    traccar_client = TraccarClient(base_url="http://127.0.0.1:8082")
    server_info = await traccar_client.check_health()
    if server_info is None:
        pytest.skip("Live Traccar container is not reachable at http://127.0.0.1:8082")

    monkeypatch.setenv("TRACCAR_SYNC_ENABLED", "true")
    monkeypatch.setenv("TRACCAR_BASE_URL", "http://127.0.0.1:8082")
    get_settings.cache_clear()

    token_a, org_a_id = await _register_and_create_org(
        client,
        name="Org A Admin",
        email="traccar.a@acmefleet.com",
        org_name="Traccar Org A",
        org_slug="traccar-org-a",
        password=strong_password,
    )
    token_b, org_b_id = await _register_and_create_org(
        client,
        name="Org B Admin",
        email="traccar.b@acmefleet.com",
        org_name="Traccar Org B",
        org_slug="traccar-org-b",
        password=strong_password,
    )

    unique_id = f"FP-TEST-{uuid.uuid4().hex[:10].upper()}"
    traccar_device_id: int | None = None

    try:
        # 1. Register device in Org A -> syncs with Traccar
        create_res = await client.post(
            f"/api/v1/organizations/{org_a_id}/devices",
            headers={"Authorization": f"Bearer {token_a}"},
            json={"name": "Test Truck 01", "unique_id": unique_id, "protocol": "osmand"},
        )
        assert create_res.status_code == 201
        device = create_res.json()
        assert device["sync_status"] == "synced"
        assert isinstance(device["traccar_device_id"], int)
        traccar_device_id = device["traccar_device_id"]

        # 2. Idempotent re-sync keeps same Traccar device ID without creating duplicates
        resync = await client.post(
            f"/api/v1/organizations/{org_a_id}/devices/{device['id']}/sync",
            headers={"Authorization": f"Bearer {token_a}"},
        )
        assert resync.status_code == 200
        assert resync.json()["traccar_device_id"] == traccar_device_id

        # 3. Cross-tenant protection: Org B cannot register same unique_id or read Org A's device
        hijack = await client.post(
            f"/api/v1/organizations/{org_b_id}/devices",
            headers={"Authorization": f"Bearer {token_b}"},
            json={"name": "Hijack Attempt", "unique_id": unique_id},
        )
        assert hijack.status_code == 409

        cross_read = await client.get(
            f"/api/v1/organizations/{org_a_id}/devices/{device['id']}",
            headers={"Authorization": f"Bearer {token_b}"},
        )
        assert cross_read.status_code == 403

        cross_idor = await client.get(
            f"/api/v1/organizations/{org_b_id}/devices/{device['id']}",
            headers={"Authorization": f"Bearer {token_b}"},
        )
        assert cross_idor.status_code == 404

        # 4. Live Traccar WebSocket receives synthetic OsmAnd GPS point and resolves Org A ownership
        received_events: list[TenantPositionEvent] = []
        received_flag = asyncio.Event()

        async def _on_position(event: TenantPositionEvent) -> None:
            if str(event.gps_device_id) == device["id"]:
                received_events.append(event)
                received_flag.set()

        listener = TraccarWebSocketListener(
            client=traccar_client,
            session_factory=get_session_factory(),
            on_position=_on_position,
        )
        listener.start()
        try:
            # Wait briefly for WebSocket handshake
            for _ in range(30):
                if listener.connected:
                    break
                await asyncio.sleep(0.1)
            assert listener.connected is True

            # Send controlled synthetic GPS point via OsmAnd protocol (port 5055)
            async with httpx.AsyncClient(timeout=5.0) as http:
                osmand_res = await http.post(
                    "http://127.0.0.1:5055/",
                    params={
                        "id": unique_id,
                        "lat": "37.7749",
                        "lon": "-122.4194",
                        "speed": "20",  # knots -> 37.04 km/h
                        "bearing": "180",
                        "altitude": "15",
                        "timestamp": str(int(time.time())),
                    },
                )
                assert osmand_res.status_code == 200

            await asyncio.wait_for(received_flag.wait(), timeout=8.0)
            assert len(received_events) >= 1
            ev = received_events[0]
            assert str(ev.organization_id) == org_a_id
            assert str(ev.gps_device_id) == device["id"]
            assert abs(ev.position.latitude - 37.7749) < 0.0001
            assert abs(ev.position.longitude - (-122.4194)) < 0.0001
            assert ev.position.speed_kmh > 30.0  # Converted knots -> km/h
        finally:
            await listener.stop()
    finally:
        if traccar_device_id is not None:
            try:
                await traccar_client.delete_device(traccar_device_id)
            except Exception:
                pass
        get_settings.cache_clear()


async def test_traccar_websocket_reconnect_handles_unreachable_host() -> None:
    bad_client = TraccarClient(base_url="http://127.0.0.1:19999", timeout_seconds=0.5)
    listener = TraccarWebSocketListener(
        client=bad_client,
        session_factory=get_session_factory(),
    )
    listener._min_backoff = 0.1
    listener._max_backoff = 0.2
    listener.start()
    try:
        for _ in range(40):
            if listener.reconnect_attempts >= 1:
                break
            await asyncio.sleep(0.1)
        assert listener.connected is False
        assert listener.reconnect_attempts >= 1
    finally:
        await listener.stop()
    assert listener.connected is False
