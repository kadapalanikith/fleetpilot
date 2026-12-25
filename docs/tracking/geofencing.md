# Geofencing Architecture

## Supported Geometries
- **Circular geofences**: `center_lat`, `center_lon`, `radius_m` (10m–100,000m), evaluated via Haversine distance.
- **Polygon geofences**: Ordered `[lat, lon]` vertices (≥ 3 points), evaluated via ray-casting point-in-polygon.

## Entry/Exit Detection & Duplicate Suppression
- Per-vehicle membership is tracked in `geofence_vehicles.last_state` (`unknown` → `inside` / `outside`).
- Initial observation initializes `last_state` without emitting a spurious alert.
- **Exit hysteresis** (`GEOFENCE_EXIT_HYSTERESIS_M = 15.0`m) expands the effective radius slightly when already `inside` to prevent repeated entry/exit flapping from GPS perimeter jitter.
- Alerts are only emitted on genuine state transitions and are further protected by `AlertService`'s cooldown window (`ALERT_COOLDOWN_SECONDS = 300`s).
- Both `geofences` and `geofence_vehicles` enforce PostgreSQL RLS (`FORCE ROW LEVEL SECURITY`).
