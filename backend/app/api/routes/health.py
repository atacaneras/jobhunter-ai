from fastapi import APIRouter
from fastapi.responses import JSONResponse
from redis import Redis
from sqlalchemy import text

from app.core.config import settings
from app.core.database import SessionLocal

router = APIRouter(tags=["health"])


@router.get("/health")
def health():
    database_status = "unavailable"
    try:
        db = SessionLocal()
        try:
            db.execute(text("SELECT 1"))
            database_status = "ok"
        finally:
            db.close()
    except Exception:
        database_status = "unavailable"

    redis_status = "unknown"
    try:
        client = Redis.from_url(settings.redis_url, socket_connect_timeout=1)
        redis_status = "ok" if client.ping() else "unavailable"
    except Exception:
        redis_status = "unavailable"

    healthy = database_status == "ok"
    payload = {
        "status": "ok" if healthy else "degraded",
        "service": settings.app_name,
        "database": database_status,
        "redis": redis_status,
    }
    return JSONResponse(payload, status_code=200 if healthy else 503)
