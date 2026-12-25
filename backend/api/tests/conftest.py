import os
import subprocess
import sys
from pathlib import Path

# Configure test environment before importing application modules.
# Runtime queries use restricted `fleetpilot_app` role (NOSUPERUSER NOBYPASSRLS)
# so PostgreSQL Row-Level Security is exercised on every integration test.
os.environ.setdefault("APP_ENV", "test")
os.environ.setdefault("RATE_LIMIT_ENABLED", "false")
os.environ.setdefault("TRACCAR_WS_ENABLED", "false")
os.environ.setdefault("TRACCAR_SYNC_ENABLED", "false")
os.environ.setdefault("TRACCAR_BASE_URL", "http://127.0.0.1:8082")
os.environ.setdefault(
    "DATABASE_URL",
    "postgresql+asyncpg://fleetpilot_app:fleetpilot_app_dev_password@localhost:5432/fleetpilot_test",
)
os.environ.setdefault(
    "MIGRATION_DATABASE_URL",
    "postgresql+asyncpg://fleetpilot:fleetpilot_dev_password@localhost:5432/fleetpilot_test",
)
os.environ.setdefault("REDIS_URL", "redis://localhost:6379/1")
os.environ.setdefault(
    "JWT_SECRET_KEY",
    "test-only-secret-key-for-fleetpilot-pytest-suite-do-not-use-in-prod",
)

from collections.abc import AsyncGenerator

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine

from app.core.config import get_settings
from app.core.database import close_database, get_engine, get_session_factory
from app.core.redis import close_redis, init_redis
from app.main import create_app


@pytest_asyncio.fixture(scope="session", autouse=True)
async def prepare_test_database() -> AsyncGenerator[None, None]:
    get_settings.cache_clear()
    api_dir = Path(__file__).resolve().parent.parent
    subprocess.run(
        [sys.executable, "-m", "alembic", "upgrade", "head"],
        cwd=api_dir,
        check=True,
    )
    get_engine()
    await init_redis()
    yield
    await close_redis()
    await close_database()


@pytest_asyncio.fixture(autouse=True)
async def clean_tables() -> AsyncGenerator[None, None]:
    yield
    settings = get_settings()
    admin_engine = create_async_engine(settings.effective_migration_database_url)
    try:
        async with admin_engine.begin() as conn:
            await conn.execute(
                text(
                    "TRUNCATE TABLE alerts, geofence_vehicles, geofences, trips, positions, "
                    "device_current_positions, gps_devices, vehicles, drivers, audit_logs, "
                    "refresh_tokens, organization_memberships, organizations, users "
                    "RESTART IDENTITY CASCADE"
                )
            )
    finally:
        await admin_engine.dispose()


@pytest_asyncio.fixture
async def db_session() -> AsyncGenerator[AsyncSession, None]:
    factory = get_session_factory()
    async with factory() as session:
        yield session


@pytest_asyncio.fixture
async def client() -> AsyncGenerator[AsyncClient, None]:
    app = create_app()
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://testserver") as ac:
        yield ac


@pytest.fixture
def strong_password() -> str:
    return "FleetPilot2026!"
