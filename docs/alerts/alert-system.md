# Operational Alert & Notification System

## Alert Categories (`AlertType`)
- `geofence_entry` / `geofence_exit` — Generated in real time by `evaluate_position_for_geofences_and_alerts`.
- `speed_threshold` — Generated when valid GPS speed exceeds `ALERT_SPEED_THRESHOLD_KMH` (default `110.0` km/h).
- `unexpected_stop`, `excessive_idle`, `communication_lost` — Modeled and supported in schema/API for scheduled evaluators.
- Note: Route deviation alerts are intentionally **not** emitted until defined expected routes are introduced in a future stage.

## Workflow & Deduplication
- Alerts transition `open` → `acknowledged` (recording `acknowledged_by_user_id` & `acknowledged_at`) → `resolved` (`resolved_at`), with audit logging on every state change.
- Cooldown window (`ALERT_COOLDOWN_SECONDS = 300`s) prevents alert storms for the same `(vehicle_id, alert_type, geofence_id)`.

## Notification Foundation (`app/services/notification_service.py`)
- Stage 2 delivers in-app alerts via `InAppNotificationChannel`.
- Extensible `NotificationChannel` Protocol prepares clean plug-in points for Push (FCM/APNs), Email, SMS, and official WhatsApp Business providers without prematurely wiring paid third-party providers.
