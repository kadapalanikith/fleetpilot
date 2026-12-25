from fastapi import APIRouter, status
from fastapi.responses import JSONResponse

from app.core.database import check_database_health
from app.core.redis import check_redis_health

router = APIRouter(tags=["health"])


@router.get("/health", summary="Application and dependency health check")
async def health_check() -> JSONResponse:
    db_ok = await check_database_health()
    redis_ok = await check_redis_health()

    overall_healthy = db_ok and redis_ok
    payload = {
        "status": "healthy" if overall_healthy else "degraded",
        "service": "fleetpilot-api",
        "checks": {
            "database": "up" if db_ok else "down",
            "redis": "up" if redis_ok else "down",
        },
    }
    return JSONResponse(
        status_code=status.HTTP_200_OK if overall_healthy else status.HTTP_503_SERVICE_UNAVAILABLE,
        content=payload,
    )
