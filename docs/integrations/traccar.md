# Traccar GPS Engine Integration

FleetPilot uses [Traccar](https://www.traccar.org/) as an independent GPS protocol and telemetry ingestion engine.

## Chosen Version & Deployment
- **Docker Image**: `traccar/traccar:6-alpine` (verified running Traccar Server `6.18.1`).
- **Database Isolation**: Traccar uses its own dedicated PostgreSQL database (`traccar`) and role (`traccar`) initialized by `infrastructure/docker/postgres-init/01-init-databases.sql`. It never shares FleetPilot's ORM-managed tables.
- **Configuration**: `infrastructure/traccar/traccar.xml` with `CONFIG_USE_ENVIRONMENT_VARIABLES=true` so no database credentials are hardcoded in XML.
- **Network Boundary**:
  - HTTP API/admin port `8082` is bound strictly to `127.0.0.1:8082` on the host (and accessible internally over Docker's private bridge network as `http://traccar:8082`).
  - OsmAnd GPS protocol port `5055` is exposed for GPS ingestion and controlled synthetic testing.
  - Web and mobile clients **never** communicate directly with Traccar and never receive Traccar credentials.

## Backend Integration Modules (`backend/api/app/integrations/traccar/`)
- `client.py` (`TraccarClient`): Async `httpx` client authenticating via `POST /api/session` (`JSESSIONID`), with automatic first-run service account bootstrap on fresh Traccar databases, timeouts, safe retries on transient errors, and zero credential logging.
- `schemas.py`: Pydantic v2 validation for Traccar server info, devices, positions (strict latitude/longitude bounds), events, and WebSocket messages.
- `mapper.py`: Normalizes Traccar positions to UTC timestamps and converts speed from knots (`1 knot = 1.852 km/h`) to km/h.
- `service.py` (`TraccarSyncService`): Idempotent device synchronization (`GET /api/devices?uniqueId=...` before `POST /api/devices`) recording `sync_status`, `last_sync_error`, and `last_synced_at`.
- `websocket.py` (`TraccarWebSocketListener`): Connects to `/api/socket` using `Cookie: JSESSIONID=...`, reconnects with bounded exponential backoff, resolves `traccar_device_id` to active FleetPilot `gps_devices`, enforces organization ownership, and dispatches tenant-scoped `TenantPositionEvent` objects.

## Device Mapping & Security
- `gps_devices.unique_id` and `gps_devices.traccar_device_id` are globally unique to prevent cross-tenant device hijacking.
- `gps_devices` is protected by PostgreSQL Row-Level Security (`FORCE ROW LEVEL SECURITY`) enforced via the restricted `fleetpilot_app` (`NOSUPERUSER NOBYPASSRLS`) role.
- Traccar license notices: Traccar is licensed under the Apache License 2.0; FleetPilot integrates strictly over Traccar's documented HTTP/WebSocket APIs without embedding Traccar source code.
