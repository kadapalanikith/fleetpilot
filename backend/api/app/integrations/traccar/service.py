import logging
from datetime import UTC, datetime

from app.core.config import get_settings
from app.integrations.traccar.client import TraccarClient
from app.integrations.traccar.exceptions import TraccarError
from app.models.enums import DeviceStatus, DeviceSyncStatus
from app.models.gps_device import GpsDevice

logger = logging.getLogger("fleetpilot.traccar.sync")


class TraccarSyncService:
    """Idempotent synchronization between FleetPilot GpsDevice records and Traccar."""

    def __init__(self, client: TraccarClient | None = None) -> None:
        self._client = client or TraccarClient()

    async def sync_device(self, device: GpsDevice) -> GpsDevice:
        settings = get_settings()
        if not settings.traccar_sync_enabled:
            return device

        disabled = device.status != DeviceStatus.ACTIVE
        try:
            if device.traccar_device_id is not None:
                traccar_dev = await self._client.update_device(
                    traccar_device_id=device.traccar_device_id,
                    name=device.name,
                    unique_id=device.unique_id,
                    disabled=disabled,
                )
            else:
                # Idempotency check: look up by uniqueId first to avoid duplicate Traccar devices
                existing = await self._client.list_devices(unique_id=device.unique_id)
                if existing:
                    traccar_dev = await self._client.update_device(
                        traccar_device_id=existing[0].id,
                        name=device.name,
                        unique_id=device.unique_id,
                        disabled=disabled,
                    )
                else:
                    traccar_dev = await self._client.create_device(
                        name=device.name,
                        unique_id=device.unique_id,
                        disabled=disabled,
                    )

            device.traccar_device_id = traccar_dev.id
            device.sync_status = DeviceSyncStatus.SYNCED
            device.last_sync_error = None
            device.last_synced_at = datetime.now(UTC)
            if traccar_dev.last_update is not None:
                device.last_communication_at = traccar_dev.last_update
            return device
        except TraccarError as exc:
            logger.warning(
                "Traccar device sync failed for device_id=%s: %s",
                device.id,
                str(exc),
            )
            device.sync_status = DeviceSyncStatus.FAILED
            device.last_sync_error = str(exc)[:500]
            return device
