import logging

from fastapi import Request

from app.core.config import get_settings
from app.core.exceptions import RateLimitError
from app.core.redis import get_redis_client, init_redis

logger = logging.getLogger("fleetpilot.rate_limit")


def get_client_ip(request: Request) -> str:
    forwarded_for = request.headers.get("X-Forwarded-For")
    if forwarded_for:
        return forwarded_for.split(",")[0].strip()
    if request.client and request.client.host:
        return request.client.host
    return "unknown"


async def enforce_auth_rate_limit(request: Request, scope: str) -> None:
    settings = get_settings()
    if not settings.rate_limit_enabled:
        return

    client_ip = get_client_ip(request)
    key = f"rl:auth:{scope}:{client_ip}"

    try:
        redis = get_redis_client() or await init_redis()
        count = await redis.incr(key)
        if count == 1:
            await redis.expire(key, settings.auth_rate_limit_window_seconds)
    except Exception:
        logger.warning("Rate limiter Redis error; skipping enforcement for scope=%s", scope)
        return

    if count > settings.auth_rate_limit_max_requests:
        raise RateLimitError()
