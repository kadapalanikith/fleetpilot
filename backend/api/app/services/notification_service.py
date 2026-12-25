import logging
from typing import Protocol

from app.models.alert import Alert

logger = logging.getLogger("fleetpilot.notifications")


class NotificationChannel(Protocol):
    name: str

    async def deliver(self, alert: Alert) -> None: ...


class InAppNotificationChannel:
    """Stage 2 in-app notification channel; alerts are persisted and queryable via API."""

    name = "in_app"

    async def deliver(self, alert: Alert) -> None:
        logger.info(
            "in_app_alert_ready",
            extra={
                "extra_fields": {
                    "alert_id": str(alert.id),
                    "organization_id": str(alert.organization_id),
                    "alert_type": alert.alert_type.value,
                    "severity": alert.severity.value,
                }
            },
        )


class NotificationService:
    """Extensible notification router (future Push, Email, SMS, WhatsApp channels plug in here)."""

    def __init__(self, channels: list[NotificationChannel] | None = None) -> None:
        self._channels: list[NotificationChannel] = channels or [InAppNotificationChannel()]

    async def notify(self, alert: Alert) -> None:
        for channel in self._channels:
            try:
                await channel.deliver(alert)
            except Exception:
                logger.exception("Notification delivery failed on channel=%s", channel.name)


notification_service = NotificationService()
