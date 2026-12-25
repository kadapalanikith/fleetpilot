from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.health import router as health_router
from app.api.v1.router import api_v1_router
from app.core.config import get_settings
from app.core.database import close_database, get_engine, get_session_factory
from app.core.exceptions import register_exception_handlers
from app.core.logging import configure_logging
from app.core.redis import close_redis, init_redis
from app.integrations.traccar.client import TraccarClient
from app.integrations.traccar.websocket import TraccarWebSocketListener
from app.middleware.request_context import RequestContextMiddleware
from app.services.geofence_service import evaluate_position_for_geofences_and_alerts
from app.services.tracking_service import (
    handle_traccar_position_event,
    register_post_ingest_hook,
)


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator[None, None]:
    settings = get_settings()
    get_engine()
    await init_redis()
    register_post_ingest_hook(evaluate_position_for_geofences_and_alerts)

    traccar_listener: TraccarWebSocketListener | None = None
    if settings.traccar_ws_enabled:
        traccar_listener = TraccarWebSocketListener(
            client=TraccarClient(),
            session_factory=get_session_factory(),
            on_position=handle_traccar_position_event,
        )
        traccar_listener.start()
    app.state.traccar_listener = traccar_listener

    try:
        yield
    finally:
        if traccar_listener is not None:
            await traccar_listener.stop()
        await close_redis()
        await close_database()


def create_app() -> FastAPI:
    settings = get_settings()
    configure_logging(settings.log_level)

    app = FastAPI(
        title="FleetPilot API",
        version="0.1.0",
        description="Multi-tenant GPS Fleet Management & Intelligence Platform API",
        docs_url="/docs",
        redoc_url="/redoc",
        openapi_url="/openapi.json",
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,
        allow_credentials=True,
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
        allow_headers=["Authorization", "Content-Type", "X-Request-ID"],
    )
    app.add_middleware(RequestContextMiddleware)

    register_exception_handlers(app)

    app.include_router(health_router)
    app.include_router(api_v1_router)

    return app


app = create_app()
