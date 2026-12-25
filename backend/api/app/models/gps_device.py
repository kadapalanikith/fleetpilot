import uuid
from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import BigInteger, DateTime, Enum, ForeignKey, Index, String, Text
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.models.enums import DeviceStatus, DeviceSyncStatus
from app.models.mixins import TimestampMixin, UUIDPrimaryKeyMixin

if TYPE_CHECKING:
    from app.models.vehicle import Vehicle


class GpsDevice(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "gps_devices"
    __table_args__ = (
        Index("ix_gps_devices_org_status", "organization_id", "status"),
        Index("ix_gps_devices_org_unique_id", "organization_id", "unique_id"),
    )

    organization_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("organizations.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    unique_id: Mapped[str] = mapped_column(String(128), nullable=False, unique=True, index=True)
    traccar_device_id: Mapped[int | None] = mapped_column(
        BigInteger,
        nullable=True,
        unique=True,
        index=True,
    )
    protocol: Mapped[str | None] = mapped_column(String(64), nullable=True)
    status: Mapped[DeviceStatus] = mapped_column(
        Enum(DeviceStatus, name="device_status", values_callable=lambda x: [e.value for e in x]),
        nullable=False,
        default=DeviceStatus.ACTIVE,
        server_default=DeviceStatus.ACTIVE.value,
    )
    sync_status: Mapped[DeviceSyncStatus] = mapped_column(
        Enum(
            DeviceSyncStatus,
            name="device_sync_status",
            values_callable=lambda x: [e.value for e in x],
        ),
        nullable=False,
        default=DeviceSyncStatus.PENDING,
        server_default=DeviceSyncStatus.PENDING.value,
    )
    last_sync_error: Mapped[str | None] = mapped_column(Text, nullable=True)
    last_synced_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    last_communication_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
    vehicle_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("vehicles.id", ondelete="SET NULL"),
        nullable=True,
        unique=True,
        index=True,
    )

    vehicle: Mapped["Vehicle | None"] = relationship("Vehicle", back_populates="gps_device")
