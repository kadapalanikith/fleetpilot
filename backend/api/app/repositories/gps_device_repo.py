import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.enums import DeviceStatus
from app.models.gps_device import GpsDevice


class GpsDeviceRepository:
    """Tenant-scoped repository for GPS devices."""

    def __init__(self, db: AsyncSession) -> None:
        self._db = db

    async def get_by_id(
        self,
        *,
        organization_id: uuid.UUID,
        device_id: uuid.UUID,
    ) -> GpsDevice | None:
        result = await self._db.execute(
            select(GpsDevice).where(
                GpsDevice.organization_id == organization_id,
                GpsDevice.id == device_id,
            )
        )
        return result.scalar_one_or_none()

    async def get_by_unique_id_in_org(
        self,
        *,
        organization_id: uuid.UUID,
        unique_id: str,
    ) -> GpsDevice | None:
        result = await self._db.execute(
            select(GpsDevice).where(
                GpsDevice.organization_id == organization_id,
                GpsDevice.unique_id == unique_id.strip(),
            )
        )
        return result.scalar_one_or_none()

    async def list_by_org(
        self,
        *,
        organization_id: uuid.UUID,
        status: DeviceStatus | None = None,
    ) -> list[GpsDevice]:
        stmt = select(GpsDevice).where(GpsDevice.organization_id == organization_id)
        if status is not None:
            stmt = stmt.where(GpsDevice.status == status)
        stmt = stmt.order_by(GpsDevice.created_at.desc())
        result = await self._db.execute(stmt)
        return list(result.scalars().all())

    async def create(
        self,
        *,
        organization_id: uuid.UUID,
        name: str,
        unique_id: str,
        protocol: str | None = None,
    ) -> GpsDevice:
        device = GpsDevice(
            organization_id=organization_id,
            name=name.strip(),
            unique_id=unique_id.strip(),
            protocol=protocol.strip() if protocol else None,
            status=DeviceStatus.ACTIVE,
        )
        self._db.add(device)
        await self._db.flush()
        return device
