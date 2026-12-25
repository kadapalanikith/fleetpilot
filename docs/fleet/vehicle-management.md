# Fleet, Vehicle, Driver & GPS Device Management

## Models & Constraints
- **`vehicles`**: Scoped by `organization_id` with `UNIQUE(organization_id, registration_number)` so different organizations can independently register matching plate numbers while duplicates within the same organization are rejected (`409`). Supports soft archiving (`DELETE /vehicles/{id}`) which cleanly detaches assigned drivers and GPS devices.
- **`drivers`**: Scoped by `organization_id`, storing operational contact and licence metadata without excessive PII. Assigned 1:1 to a vehicle via `vehicles.assigned_driver_id` (`UNIQUE`).
- **`gps_devices`**: Globally unique `unique_id` and `traccar_device_id` prevent cross-tenant hardware hijacking. Mapped 1:1 to a vehicle via `gps_devices.vehicle_id` (`UNIQUE`), strictly validating that both device and vehicle belong to the same organization.

## API Endpoints (`/api/v1/organizations/{organization_id}`)
- `GET /fleet/overview` — Real database metrics (total/active/inactive vehicles, recent GPS within 15m, drivers, assigned/unassigned vehicles, synced devices).
- `POST/GET /vehicles`, `GET/PATCH/DELETE /vehicles/{vehicle_id}`
- `POST/GET /drivers`, `GET/PATCH/DELETE /drivers/{driver_id}`, `POST /drivers/{driver_id}/assign-vehicle`
- `POST/GET /devices`, `GET/PATCH /devices/{device_id}`, `POST /devices/{device_id}/sync`, `POST /devices/{device_id}/assign-vehicle`
