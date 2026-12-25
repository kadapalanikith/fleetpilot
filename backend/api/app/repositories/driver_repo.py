import uuid
from datetime import date

from sqlalchemy import or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.driver import Driver
from app.models.enums import DriverEmploymentStatus


class DriverRepository:
    def __init__(self, db: AsyncSession) -> None:
        self._db = db

    async def get_by_id(
        self,
        *,
        organization_id: uuid.UUID,
        driver_id: uuid.UUID,
    ) -> Driver | None:
        result = await self._db.execute(
            select(Driver).where(Driver.organization_id == organization_id, Driver.id == driver_id)
        )
        return result.scalar_one_or_none()

    async def list_by_org(
        self,
        *,
        organization_id: uuid.UUID,
        search: str | None = None,
        status: DriverEmploymentStatus | None = None,
        limit: int = 100,
        offset: int = 0,
    ) -> list[Driver]:
        stmt = select(Driver).where(Driver.organization_id == organization_id)
        if status is not None:
            stmt = stmt.where(Driver.employment_status == status)
        else:
            stmt = stmt.where(Driver.employment_status != DriverEmploymentStatus.ARCHIVED)
        if search:
            pattern = f"%{search.strip()}%"
            stmt = stmt.where(
                or_(
                    Driver.full_name.ilike(pattern),
                    Driver.phone_number.ilike(pattern),
                    Driver.email.ilike(pattern),
                    Driver.licence_number.ilike(pattern),
                )
            )
        stmt = stmt.order_by(Driver.created_at.desc()).limit(limit).offset(offset)
        result = await self._db.execute(stmt)
        return list(result.scalars().all())

    async def create(
        self,
        *,
        organization_id: uuid.UUID,
        full_name: str,
        phone_number: str | None,
        email: str | None,
        licence_number: str | None,
        licence_expiry_date: date | None,
    ) -> Driver:
        driver = Driver(
            organization_id=organization_id,
            full_name=full_name,
            phone_number=phone_number,
            email=email,
            licence_number=licence_number,
            licence_expiry_date=licence_expiry_date,
            employment_status=DriverEmploymentStatus.ACTIVE,
        )
        self._db.add(driver)
        await self._db.flush()
        return driver
