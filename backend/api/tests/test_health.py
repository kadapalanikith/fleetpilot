from httpx import AsyncClient


async def test_health_endpoint_reports_healthy(client: AsyncClient) -> None:
    response = await client.get("/health")
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "healthy"
    assert body["service"] == "fleetpilot-api"
    assert body["checks"] == {"database": "up", "redis": "up"}
    # Ensure no infrastructure secrets or connection strings leak
    serialized = str(body).lower()
    assert "password" not in serialized
    assert "postgres://" not in serialized
    assert "redis://" not in serialized
