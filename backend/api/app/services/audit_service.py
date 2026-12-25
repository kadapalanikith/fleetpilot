import uuid
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from app.repositories.audit_repo import AuditRepository

_FORBIDDEN_METADATA_KEYS = frozenset(
    {"password", "password_hash", "access_token", "refresh_token", "token", "secret"}
)


def _sanitize_metadata(metadata: dict[str, Any] | None) -> dict[str, Any]:
    if not metadata:
        return {}
    return {
        k: v
        for k, v in metadata.items()
        if k.lower() not in _FORBIDDEN_METADATA_KEYS
    }


class AuditService:
    def __init__(self, db: AsyncSession) -> None:
        self._repo = AuditRepository(db)

    async def record(
        self,
        *,
        action: str,
        resource_type: str,
        resource_id: str | None = None,
        organization_id: uuid.UUID | None = None,
        actor_user_id: uuid.UUID | None = None,
        metadata: dict[str, Any] | None = None,
        ip_address: str | None = None,
    ) -> None:
        await self._repo.create(
            action=action,
            resource_type=resource_type,
            resource_id=resource_id,
            organization_id=organization_id,
            actor_user_id=actor_user_id,
            metadata=_sanitize_metadata(metadata),
            ip_address=ip_address,
        )
