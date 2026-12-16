from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, Field

ApplicationStatus = Literal[
    "saved",
    "applied",
    "interview",
    "offer",
    "rejected",
    "withdrawn",
]


class ApplicationCreate(BaseModel):
    job_id: UUID
    status: ApplicationStatus = "saved"
    notes: str | None = None


class ApplicationUpdate(BaseModel):
    status: ApplicationStatus | None = None
    notes: str | None = None
    follow_up_at: datetime | None = None
    interview_at: datetime | None = None


class ApplicationEventResponse(BaseModel):
    id: int
    status: str
    note: str | None
    created_at: datetime

    model_config = {"from_attributes": True}


class ApplicationResponse(BaseModel):
    id: UUID
    job_id: UUID | None
    job_title: str
    company: str
    application_url: str
    source: str
    status: str
    notes: str | None
    applied_at: datetime | None
    follow_up_at: datetime | None
    interview_at: datetime | None = None
    created_at: datetime
    updated_at: datetime
    events: list[ApplicationEventResponse] = Field(default_factory=list)
