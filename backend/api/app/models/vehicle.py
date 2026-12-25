import uuid
from typing import TYPE_CHECKING

from sqlalchemy import Enum, ForeignKey, Index, Integer, String, UniqueConstraint
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.models.enums import FuelType, VehicleStatus, VehicleType
from app.models.mixins import TimestampMixin, UUIDPrimaryKeyMixin

if TYPE_CHECKING:
    from app.models.driver import Driver
    from app.models.gps_device import GpsDevice


class Vehicle(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "vehicles"
    __table_args__ = (
        UniqueConstraint(
            "organization_id",
            "registration_number",
            name="uq_vehicles_org_registration_number",
        ),
        Index("ix_vehicles_org_status", "organization_id", "status"),
        Index("ix_vehicles_org_type", "organization_id", "vehicle_type"),
    )

    organization_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("organizations.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    registration_number: Mapped[str] = mapped_column(String(64), nullable=False)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    vehicle_type: Mapped[VehicleType] = mapped_column(
        Enum(VehicleType, name="vehicle_type", values_callable=lambda x: [e.value for e in x]),
        nullable=False,
        default=VehicleType.TRUCK,
        server_default=VehicleType.TRUCK.value,
    )
    manufacturer: Mapped[str | None] = mapped_column(String(100), nullable=True)
    model: Mapped[str | None] = mapped_column(String(100), nullable=True)
    manufacturing_year: Mapped[int | None] = mapped_column(Integer, nullable=True)
    fuel_type: Mapped[FuelType] = mapped_column(
        Enum(FuelType, name="fuel_type", values_callable=lambda x: [e.value for e in x]),
        nullable=False,
        default=FuelType.DIESEL,
        server_default=FuelType.DIESEL.value,
    )
    assigned_driver_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("drivers.id", ondelete="SET NULL"),
        nullable=True,
        unique=True,
        index=True,
    )
    status: Mapped[VehicleStatus] = mapped_column(
        Enum(VehicleStatus, name="vehicle_status", values_callable=lambda x: [e.value for e in x]),
        nullable=False,
        default=VehicleStatus.ACTIVE,
        server_default=VehicleStatus.ACTIVE.value,
    )

    assigned_driver: Mapped["Driver | None"] = relationship("Driver", lazy="joined")
    gps_device: Mapped["GpsDevice | None"] = relationship(
        "GpsDevice",
        back_populates="vehicle",
        uselist=False,
        lazy="joined",
    )
