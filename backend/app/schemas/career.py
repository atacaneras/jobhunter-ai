from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, HttpUrl


# WORK EXPERIENCE

class WorkExperienceCreate(BaseModel):
    job_title: str = Field(min_length=1, max_length=200)
    company: str = Field(min_length=1, max_length=200)
    location: str | None = Field(default=None, max_length=200)
    start_date: str | None = Field(default=None, max_length=50)
    end_date: str | None = Field(default=None, max_length=50)
    description: list[str] = Field(default_factory=list)
    sort_order: int = 0


class WorkExperienceUpdate(BaseModel):
    job_title: str | None = Field(default=None, min_length=1, max_length=200)
    company: str | None = Field(default=None, min_length=1, max_length=200)
    location: str | None = Field(default=None, max_length=200)
    start_date: str | None = Field(default=None, max_length=50)
    end_date: str | None = Field(default=None, max_length=50)
    description: list[str] | None = None
    sort_order: int | None = None


class WorkExperienceResponse(BaseModel):
    id: UUID
    job_title: str
    company: str
    location: str | None
    start_date: str | None
    end_date: str | None
    description: list[str]
    sort_order: int

    model_config = ConfigDict(from_attributes=True)


# EDUCATION

class EducationCreate(BaseModel):
    institution: str = Field(min_length=1, max_length=250)
    degree: str | None = Field(default=None, max_length=150)
    field_of_study: str | None = Field(default=None, max_length=200)
    start_date: str | None = Field(default=None, max_length=50)
    end_date: str | None = Field(default=None, max_length=50)
    sort_order: int = 0


class EducationUpdate(BaseModel):
    institution: str | None = Field(default=None, min_length=1, max_length=250)
    degree: str | None = Field(default=None, max_length=150)
    field_of_study: str | None = Field(default=None, max_length=200)
    start_date: str | None = Field(default=None, max_length=50)
    end_date: str | None = Field(default=None, max_length=50)
    sort_order: int | None = None


class EducationResponse(BaseModel):
    id: UUID
    institution: str
    degree: str | None
    field_of_study: str | None
    start_date: str | None
    end_date: str | None
    sort_order: int

    model_config = ConfigDict(from_attributes=True)


# CERTIFICATIONS

class CertificationCreate(BaseModel):
    name: str = Field(min_length=1, max_length=250)
    issuer: str | None = Field(default=None, max_length=200)
    issue_date: str | None = Field(default=None, max_length=50)
    expiry_date: str | None = Field(default=None, max_length=50)
    credential_id: str | None = Field(default=None, max_length=200)
    credential_url: str | None = Field(default=None, max_length=500)
    sort_order: int = 0


class CertificationUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=250)
    issuer: str | None = Field(default=None, max_length=200)
    issue_date: str | None = Field(default=None, max_length=50)
    expiry_date: str | None = Field(default=None, max_length=50)
    credential_id: str | None = Field(default=None, max_length=200)
    credential_url: str | None = Field(default=None, max_length=500)
    sort_order: int | None = None


class CertificationResponse(BaseModel):
    id: UUID
    name: str
    issuer: str | None
    issue_date: str | None
    expiry_date: str | None
    credential_id: str | None
    credential_url: str | None
    sort_order: int

    model_config = ConfigDict(from_attributes=True)
