from uuid import UUID

from pydantic import BaseModel, Field, ConfigDict


class ProfileUpdate(BaseModel):
    full_name: str | None = Field(default=None, max_length=150)
    headline: str | None = Field(default=None, max_length=250)
    summary: str | None = None

    experience_level: str | None = None

    skills: list[str] | None = None
    target_job_titles: list[str] | None = None
    preferred_locations: list[str] | None = None
    work_modes: list[str] | None = None
    languages: list[str] | None = None
    employment_types: list[str] | None = None

    salary_min: int | None = Field(default=None, ge=0)
    salary_max: int | None = Field(default=None, ge=0)
    salary_currency: str | None = Field(default=None, max_length=10)

    open_to_relocation: bool | None = None


class ProfileImportRequest(BaseModel):
    resume_id: UUID | None = None
    text: str | None = Field(default=None, max_length=200_000)
    overwrite: bool = False


class ProfileImportResponse(BaseModel):
    applied: dict[str, list[str]]
    skipped_fields: list[str]
    profile_completeness: int


class ProfileResponse(BaseModel):
    id: UUID
    user_id: UUID

    full_name: str | None
    headline: str | None
    summary: str | None

    experience_level: str | None

    skills: list[str]
    target_job_titles: list[str]
    preferred_locations: list[str]
    work_modes: list[str]
    languages: list[str]
    employment_types: list[str]

    salary_min: int | None
    salary_max: int | None
    salary_currency: str
    open_to_relocation: bool

    model_config = ConfigDict(from_attributes=True)