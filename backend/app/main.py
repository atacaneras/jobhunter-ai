from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.core.config import settings
from app.api.routes.health import router as health_router
from app.api.routes.auth import router as auth_router
from app.api.routes.profile import router as profile_router
from app.api.routes.resumes import router as resumes_router
from app.api.routes.career import router as career_router
from app.api.routes.jobs import router as jobs_router
from app.api.routes.admin import router as admin_router
from app.api.routes.applications import router as applications_router
from app.api.routes.saved_searches import router as saved_searches_router

app = FastAPI(
    title=settings.app_name,
    version="0.1.0",
)

if settings.sentry_dsn:
    try:
        import sentry_sdk

        sentry_sdk.init(
            dsn=settings.sentry_dsn,
            traces_sample_rate=0.1,
            environment=settings.app_env,
            send_default_pii=False,
        )
    except Exception:
        pass

from app.core.rate_limit import RateLimitMiddleware

app.add_middleware(RateLimitMiddleware)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(health_router, prefix="/api")
app.include_router(auth_router, prefix="/api")
app.include_router(profile_router, prefix="/api")
app.include_router(resumes_router, prefix="/api")
app.include_router(career_router, prefix="/api")
app.include_router(jobs_router, prefix="/api")
app.include_router(admin_router, prefix="/api")
app.include_router(applications_router, prefix="/api")
app.include_router(saved_searches_router, prefix="/api")

@app.get("/")
def root():
    return {
        "name": settings.app_name,
        "status": "running",
    }
