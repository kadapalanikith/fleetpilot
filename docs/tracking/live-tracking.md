# Live GPS Tracking & Map Architecture

## Real-Time Data Flow
```text
GPS Hardware ─► Traccar (:5055) ─► Traccar WS (/api/socket)
                                         │
                                         ▼
                             FleetPilot Backend (TraccarWebSocketListener)
                                         │ validates payload & resolves org ownership
                                         ▼
                             TrackingService.ingest_event()
                               ├─► PostgreSQL (positions + device_current_positions)
                               ├─► M6 Hooks (geofences + speed alerts)
                               └─► TenantWebSocketHub (org-scoped bounded queues)
                                         │
                                         ▼
                             WS /api/v1/organizations/{id}/tracking/ws
                                         │
                                         ▼
                             FleetPilot Web (MapLibre GL JS)
```

## Mapping Provider Evaluation
- **Selected Renderer**: **MapLibre GL JS** (`maplibre-gl` v5) — open-source (BSD-3-Clause), zero vendor lock-in, supports vector and raster tiles, markers, popups, and GeoJSON polylines.
- **Development Tiles**: OpenStreetMap standard raster tiles (`tile.openstreetmap.org`) with required `© OpenStreetMap contributors` attribution.
- **Production Licensing Note**: Public OSM tiles are subject to the OSM Tile Usage Policy and are **not** licensed for high-volume production traffic. For production deployments, swap the style URL to a commercial or self-hosted tile provider (e.g., MapTiler, Protomaps/PMTiles, or AWS Location Service).

## Freshness vs. Movement Classification
Communication freshness is evaluated independently of vehicle speed so parked vehicles are never mislabeled as offline:
- `live`: GPS fix ≤ 120s old
- `delayed`: 120s < age ≤ 900s
- `stale`: 900s < age ≤ 3600s
- `offline`: age > 3600s or no position recorded
- `movement_status`: `moving` (speed ≥ 3.0 km/h), `stopped` (speed < 3.0 km/h when live/delayed), `unknown` (stale/offline).
