import uuid
from datetime import datetime

from sqlalchemy import DateTime, Enum, Float, ForeignKey, Index, String, UniqueConstraint
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.models.enums import GeofenceGeometryType, GeofencePresenceState, GeofenceStatus
from app.models.mixins import TimestampMixin, UUIDPrimaryKeyMixin


class Geofence(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "geofences"
    __table_args__ = (Index("ix_geofences_org_status", "organization_id", "status"),)

    organization_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("organizations.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    geometry_type: Mapped[GeofenceGeometryType] = mapped_column(
        Enum(
            GeofenceGeometryType,
            name="geofence_geometry_type",
            values_callable=lambda x: [e.value for e in x],
        ),
        nullable=False,
    )
    center_lat: Mapped[float | None] = mapped_column(Float, nullable=True)
    center_lon: Mapped[float | None] = mapped_column(Float, nullable=True)
    radius_m: Mapped[float | None] = mapped_column(Float, nullable=True)
    polygon_json: Mapped[list[list[float]] | None] = mapped_column(JSONB, nullable=True)
    status: Mapped[GeofenceStatus] = mapped_column(
        Enum(
            GeofenceStatus,
            name="geofence_status",
            values_callable=lambda x: [e.value for e in x],
        ),
        nullable=False,
        default=GeofenceStatus.ACTIVE,
        server_default=GeofenceStatus.ACTIVE.value,
    )

    vehicle_links: Mapped[list["GeofenceVehicle"]] = relationship(
        back_populates="geofence",
        cascade="all, delete-orphan",
        lazy="selectin",
    )


class GeofenceVehicle(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "geofence_vehicles"
    __table_args__ = (
        UniqueConstraint("geofence_id", "vehicle_id", name="uq_geofence_vehicle"),
        Index("ix_geofence_vehicles_org_vehicle", "organization_id", "vehicle_id"),
    )

    organization_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("organizations.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    geofence_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("geofences.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    vehicle_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("vehicles.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    last_state: Mapped[GeofencePresenceState] = mapped_column(
        Enum(
            GeofencePresenceState,
            name="geofence_presence_state",
            values_callable=lambda x: [e.value for e in x],
        ),
        nullable=False,
        default=GeofencePresenceState.UNKNOWN,
        server_default=GeofencePresenceState.UNKNOWN.value,
    )
    last_transition_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    geofence: Mapped["Geofence"] = relationship(back_populates="vehicle_links")
