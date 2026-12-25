import uuid

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession


async def set_rls_context(
    db: AsyncSession,
    *,
    organization_id: uuid.UUID | None = None,
    user_id: uuid.UUID | None = None,
    is_platform_super_admin: bool = False,
) -> None:
    """Set transaction-scoped (SET LOCAL) PostgreSQL RLS session variables.

    Using is_local=true ensures values automatically clear on COMMIT/ROLLBACK,
    preventing tenant context leakage across pooled database connections.
    """
    await db.execute(
        text(
            "SELECT "
            "set_config('app.current_org_id', :org_id, true), "
            "set_config('app.current_user_id', :user_id, true), "
            "set_config('app.is_super_admin', :is_super_admin, true)"
        ),
        {
            "org_id": str(organization_id) if organization_id else "",
            "user_id": str(user_id) if user_id else "",
            "is_super_admin": "true" if is_platform_super_admin else "false",
        },
    )
