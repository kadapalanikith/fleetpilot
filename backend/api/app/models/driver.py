import uuid
from datetime import date

from sqlalchemy import Date, Enum, ForeignKey, Index, String
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base
from app.models.enums import DriverEmploymentStatus
from app.models.mixins import TimestampMixin, UUIDPrimaryKeyMixin


class Driver(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "drivers"
    __table_args__ = (
        Index("ix_drivers_org_status", "organization_id", "employment_status"),
        Index("ix_drivers_org_name", "organization_id", "full_name"),
    )

    organization_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("organizations.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    full_name: Mapped[str] = mapped_column(String(200), nullable=False)
    phone_number: Mapped[str | None] = mapped_column(String(32), nullable=True)
    email: Mapped[str | None] = mapped_column(String(320), nullable=True)
    licence_number: Mapped[str | None] = mapped_column(String(64), nullable=True)
    licence_expiry_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    employment_status: Mapped[DriverEmploymentStatus] = mapped_column(
        Enum(
            DriverEmploymentStatus,
            name="driver_employment_status",
            values_callable=lambda x: [e.value for e in x],
        ),
        nullable=False,
        default=DriverEmploymentStatus.ACTIVE,
        server_default=DriverEmploymentStatus.ACTIVE.value,
    )
