import time
from collections import defaultdict, deque

from fastapi import Request
from fastapi.responses import JSONResponse
from starlette.middleware.base import BaseHTTPMiddleware

from app.core.config import settings

AUTH_PATHS = (
    "/api/auth/login",
    "/api/auth/register",
    "/api/auth/forgot-password",
    "/api/auth/refresh",
)
WINDOW_SECONDS = 60
AUTH_LIMIT = 30
GLOBAL_LIMIT = 300


class RateLimitMiddleware(BaseHTTPMiddleware):
    """IP başına sabit pencere hız sınırı (test ortamında devre dışı)."""

    def __init__(self, app) -> None:
        super().__init__(app)
        self._hits: dict[tuple[str, str], deque[float]] = defaultdict(deque)

    async def dispatch(self, request: Request, call_next):
        if settings.app_env != "production":
            return await call_next(request)

        is_auth = request.url.path.startswith(AUTH_PATHS)
        limit = AUTH_LIMIT if is_auth else GLOBAL_LIMIT
        client_ip = request.client.host if request.client else "unknown"
        key = (client_ip, "auth" if is_auth else "global")

        now = time.time()
        hits = self._hits[key]
        while hits and hits[0] < now - WINDOW_SECONDS:
            hits.popleft()

        if len(hits) >= limit:
            return JSONResponse(
                status_code=429,
                content={
                    "detail": "Çok fazla istek gönderdin. Biraz bekleyip tekrar dene."
                },
            )

        hits.append(now)
        return await call_next(request)
