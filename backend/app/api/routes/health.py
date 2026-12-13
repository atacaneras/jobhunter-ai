from fastapi import APIRouter
from redis import Redis
from app.core.config import settings

router = APIRouter(tags=["health"])


@router.get("/health")
def health():
    redis_status = "unknown"
    try:
        client = Redis.from_url(settings.redis_url, socket_connect_timeout=1)
        redis_status = "ok" if client.ping() else "unavailable"
    except Exception:
        redis_status = "unavailable"

    return {
        "status": "ok",
        "service": settings.app_name,
        "redis": redis_status,
    }
