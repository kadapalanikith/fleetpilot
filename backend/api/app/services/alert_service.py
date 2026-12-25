import uuid
from datetime import UTC, datetime, timedelta
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.exceptions import NotFoundError
from app.models.alert import Alert
from app.models.enums import AlertSeverity, AlertStatus, AlertType
from app.models.user import User
from app.schemas.operations import AlertResponse
from app.services.audit_service import AuditService
from app.services.notification_service import notification_service


class AlertService:
    def __init__(self, db: AsyncSession) -> None:
        self._db = db
        self._audit = AuditService(db)

    async def create_alert_if_not_suppressed(
        self,
        *,
        organization_id: uuid.UUID,
        vehicle_id: uuid.UUID | None,
        gps_device_id: uuid.UUID | None,
        geofence_id: uuid.UUID | None = None,
        alert_type: AlertType,
        severity: AlertSeverity,
        title: str,
        description: str,
        event_time: datetime,
        metadata: dict[str, Any] | None = None,
    ) -> Alert | None:
        """Creates an alert unless a duplicate alert was already emitted within cooldown."""
        settings = get_settings()
        cutoff = event_time - timedelta(seconds=settings.alert_cooldown_seconds)
        stmt = select(Alert).where(
            Alert.organization_id == organization_id,
            Alert.vehicle_id == vehicle_id,
            Alert.alert_type == alert_type,
            Alert.event_time >= cutoff,
        )
        if geofence_id is not None:
            stmt = stmt.where(Alert.geofence_id == geofence_id)
        existing = (await self._db.execute(stmt.limit(1))).scalar_one_or_none()
        if existing is not None:
            return None

        alert = Alert(
            organization_id=organization_id,
            vehicle_id=vehicle_id,
            gps_device_id=gps_device_id,
            geofence_id=geofence_id,
            alert_type=alert_type,
            severity=severity,
            title=title,
            description=description,
            event_time=event_time,
            status=AlertStatus.OPEN,
            metadata_json=metadata or {},
        )
        self._db.add(alert)
        await self._db.flush()
        await notification_service.notify(alert)
        return alert

    async def list_alerts(
        self,
        *,
        organization_id: uuid.UUID,
        status: AlertStatus | None = None,
        alert_type: AlertType | None = None,
        severity: AlertSeverity | None = None,
        vehicle_id: uuid.UUID | None = None,
        limit: int = 100,
    ) -> list[AlertResponse]:
        stmt = select(Alert).where(Alert.organization_id == organization_id)
        if status is not None:
            stmt = stmt.where(Alert.status == status)
        if alert_type is not None:
            stmt = stmt.where(Alert.alert_type == alert_type)
        if severity is not None:
            stmt = stmt.where(Alert.severity == severity)
        if vehicle_id is not None:
            stmt = stmt.where(Alert.vehicle_id == vehicle_id)
        stmt = stmt.order_by(Alert.event_time.desc()).limit(limit)
        rows = (await self._db.execute(stmt)).scalars().all()
        return [AlertResponse.model_validate(a) for a in rows]

    async def acknowledge_alert(
        self,
        *,
        organization_id: uuid.UUID,
        alert_id: uuid.UUID,
        actor: User,
        ip_address: str | None = None,
    ) -> AlertResponse:
        alert = (
            await self._db.execute(
                select(Alert).where(Alert.organization_id == organization_id, Alert.id == alert_id)
            )
        ).scalar_one_or_none()
        if alert is None:
            raise NotFoundError("Alert not found", code="alert_not_found")

        alert.status = AlertStatus.ACKNOWLEDGED
        alert.acknowledged_by_user_id = actor.id
        alert.acknowledged_at = datetime.now(UTC)

        await self._audit.record(
            action="alert.acknowledged",
            resource_type="alert",
            resource_id=str(alert.id),
            organization_id=organization_id,
            actor_user_id=actor.id,
            ip_address=ip_address,
        )
        await self._db.flush()
        await self._db.refresh(alert)
        response = AlertResponse.model_validate(alert)
        await self._db.commit()
        return response

    async def resolve_alert(
        self,
        *,
        organization_id: uuid.UUID,
        alert_id: uuid.UUID,
        actor: User,
        ip_address: str | None = None,
    ) -> AlertResponse:
        alert = (
            await self._db.execute(
                select(Alert).where(Alert.organization_id == organization_id, Alert.id == alert_id)
            )
        ).scalar_one_or_none()
        if alert is None:
            raise NotFoundError("Alert not found", code="alert_not_found")

        now = datetime.now(UTC)
        alert.status = AlertStatus.RESOLVED
        if alert.acknowledged_at is None:
            alert.acknowledged_by_user_id = actor.id
            alert.acknowledged_at = now
        alert.resolved_at = now

        await self._audit.record(
            action="alert.resolved",
            resource_type="alert",
            resource_id=str(alert.id),
            organization_id=organization_id,
            actor_user_id=actor.id,
            ip_address=ip_address,
        )
        await self._db.flush()
        await self._db.refresh(alert)
        response = AlertResponse.model_validate(alert)
        await self._db.commit()
        return response
