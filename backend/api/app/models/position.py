import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import (
    BigInteger,
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Index,
    UniqueConstraint,
    func,
)
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base
from app.models.mixins import UUIDPrimaryKeyMixin


class Position(UUIDPrimaryKeyMixin, Base):
    """Historical GPS positions, indexed for tenant-scoped time-range queries."""

    __tablename__ = "positions"
    __table_args__ = (
        UniqueConstraint(
            "organization_id",
            "gps_device_id",
            "gps_time",
            name="uq_positions_org_device_time",
        ),
        Index("ix_positions_org_device_time", "organization_id", "gps_device_id", "gps_time"),
        Index("ix_positions_org_vehicle_time", "organization_id", "vehicle_id", "gps_time"),
    )

    organization_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("organizations.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    gps_device_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("gps_devices.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    vehicle_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("vehicles.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    traccar_position_id: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    latitude: Mapped[float] = mapped_column(Float, nullable=False)
    longitude: Mapped[float] = mapped_column(Float, nullable=False)
    altitude_m: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    speed_kmh: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    course_deg: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    valid: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    gps_time: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, index=True)
    server_time: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    attributes_json: Mapped[dict[str, Any]] = mapped_column(
        JSONB,
        nullable=False,
        default=dict,
        server_default="{}",
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )


class DeviceCurrentPosition(Base):
    """Fast O(1) lookup table storing only the latest valid position per GPS device."""

    __tablename__ = "device_current_positions"
    __table_args__ = (
        Index("ix_device_current_pos_org_vehicle", "organization_id", "vehicle_id"),
    )

    gps_device_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("gps_devices.id", ondelete="CASCADE"),
        primary_key=True,
    )
    organization_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("organizations.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    vehicle_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("vehicles.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    latitude: Mapped[float] = mapped_column(Float, nullable=False)
    longitude: Mapped[float] = mapped_column(Float, nullable=False)
    altitude_m: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    speed_kmh: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    course_deg: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    gps_time: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    server_time: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
        onupdate=func.now(),
    )
