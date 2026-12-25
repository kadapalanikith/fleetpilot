# Position Data Storage Strategy

## Two-Table Separation
1. **`device_current_positions`** (1 row per GPS device): Provides O(1) live map lookups without scanning historical telemetry. Out-of-order stale packets (`gps_time < existing.gps_time`) and invalid GPS fixes (`valid = false`) never overwrite live state.
2. **`positions`** (historical time-series):
   - Deduplicated via `UNIQUE(organization_id, gps_device_id, gps_time)` with `ON CONFLICT DO NOTHING`.
   - Indexed by `(organization_id, gps_device_id, gps_time)` and `(organization_id, vehicle_id, gps_time)`.
   - Bounded API queries (`limit <= 1000` per request) with Haversine distance estimation.
   - Configurable retention target (`POSITION_RETENTION_DAYS=90`); table partitioning by month is deferred until measured telemetry volume justifies it.
   - Both tables enforce PostgreSQL Row-Level Security (`FORCE ROW LEVEL SECURITY`).
