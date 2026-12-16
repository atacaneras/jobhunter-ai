from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, HttpUrl


class JobCreate(BaseModel):
    source: str = Field(min_length=1, max_length=100)
    source_job_id: str | None = Field(default=None, max_length=250)

    title: str = Field(min_length=1, max_length=300)
    company: str = Field(min_length=1, max_length=250)

    location: str | None = Field(default=None, max_length=250)
    country: str | None = Field(default=None, max_length=100)

    description: str | None = None

    employment_type: str | None = Field(default=None, max_length=100)
    work_mode: str | None = Field(default=None, max_length=100)
    experience_level: str | None = Field(default=None, max_length=100)

    salary_min: int | None = Field(default=None, ge=0)
    salary_max: int | None = Field(default=None, ge=0)
    salary_currency: str | None = Field(default=None, max_length=10)

    application_url: HttpUrl

    skills: list[str] = Field(default_factory=list)

    published_at: datetime | None = None
    expires_at: datetime | None = None


class JobResponse(BaseModel):
    id: UUID

    source: str
    source_job_id: str | None

    title: str
    company: str

    location: str | None
    country: str | None

    description: str | None

    employment_type: str | None
    work_mode: str | None
    experience_level: str | None

    salary_min: int | None
    salary_max: int | None
    salary_currency: str | None

    application_url: str

    skills: list[str]

    published_at: datetime | None
    expires_at: datetime | None

    is_active: bool
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class JobSearchResponse(BaseModel):
    items: list[JobResponse]
    total: int
    page: int
    page_size: int
    total_pages: int


class JobMatchResponse(JobResponse):
    match_score: int
    matched_skills: list[str] = Field(default_factory=list)
    missing_skills: list[str] = Field(default_factory=list)
    suggestions: list[str] = Field(default_factory=list)
    match_reasons: list[str] = Field(default_factory=list)
    why_low: list[str] = Field(default_factory=list)


class JobMatchSearchResponse(BaseModel):
    items: list[JobMatchResponse]
    total: int
    page: int
    page_size: int
    total_pages: int


ReportReason = Literal["broken_link", "duplicate", "irrelevant", "spam", "other"]


class JobReportCreate(BaseModel):
    reason: ReportReason
    detail: str | None = Field(default=None, max_length=1000)


class JobReportResponse(BaseModel):
    id: UUID
    job_id: UUID
    reason: str
    detail: str | None
    status: str
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class JobHideResponse(BaseModel):
    hidden: bool


class AdminJobReportResponse(BaseModel):
    id: UUID
    job_id: UUID
    job_title: str
    company: str
    reporter_email: str
    reason: str
    detail: str | None
    status: str
    created_at: datetime


class ReportResolveRequest(BaseModel):
    action: Literal["dismiss", "deactivate"]


class SavedSearchCreate(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    criteria: dict = Field(default_factory=dict)
    notify_in_app: bool = True
    notify_email: bool = True
    frequency: Literal["instant", "daily"] = "instant"


class SavedSearchUpdate(BaseModel):
    notify_in_app: bool | None = None
    notify_email: bool | None = None
    frequency: Literal["instant", "daily"] | None = None


class SavedSearchResponse(BaseModel):
    id: UUID
    name: str
    criteria: dict
    notify_in_app: bool
    notify_email: bool
    frequency: str
    created_at: datetime
    new_count: int = 0

    model_config = ConfigDict(from_attributes=True)


class NotificationResponse(BaseModel):
    id: UUID
    kind: str
    title: str
    body: str
    payload: dict
    is_read: bool
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class UnreadCountResponse(BaseModel):
    count: int


class CoverLetterResponse(BaseModel):
    cover_letter: str
