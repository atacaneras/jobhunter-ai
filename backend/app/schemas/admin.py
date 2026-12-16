from datetime import date, datetime

from pydantic import BaseModel


class SourceSyncEventResponse(BaseModel):
    id: int
    source: str
    status: str
    jobs_count: int
    error: str | None
    started_at: datetime
    finished_at: datetime | None
    duration_ms: int | None

    model_config = {"from_attributes": True}


class SourceStatusResponse(BaseModel):
    source: str
    last_attempt_at: datetime | None
    last_successful_full_sync_at: datetime | None
    supports_full_sync: bool = False
    last_status: str | None
    last_error: str | None
    last_jobs_count: int
    active_jobs: int
    total_jobs: int
    consecutive_failures: int
    success_rate_24h: float | None
    runs_24h: int
    events: list[SourceSyncEventResponse]


class SourceListResponse(BaseModel):
    items: list[SourceStatusResponse]


class DailyJobCountResponse(BaseModel):
    date: date
    count: int
