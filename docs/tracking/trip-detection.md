# Trip Detection & Route Playback

## Detection Algorithm (`TripService.detect_trips`)
Processes valid (`valid = true`) ordered historical positions for a vehicle within a requested window using configurable thresholds:
- **Moving threshold**: `POSITION_MOVING_SPEED_KMH = 3.0` km/h (or spatial step ≥ 25m).
- **Stop split threshold**: `TRIP_STOP_DURATION_SECONDS = 180`s (3 minutes stopped closes a trip).
- **Telemetry gap split**: `TRIP_MAX_GAP_SECONDS = 900`s (15 minutes without GPS closes the active segment).
- **GPS jitter filter**: Hops < 15m below moving speed are excluded from distance accumulation.
- **Minimum trip distance**: `TRIP_MIN_DISTANCE_KM = 0.1` km (prevents noise-only trips).
- **Idempotency**: Re-running detection for a window replaces previously generated trips in that window cleanly.

## Known Limitations
- Distance is estimated via point-to-point Haversine (no map-matching/road-snapping yet); sparse GPS intervals on curved roads slightly underestimate true odometer distance.
- Route playback (`GET /trips/{trip_id}`) is strictly separated from live tracking and caps returned points at 2,000 per trip.
