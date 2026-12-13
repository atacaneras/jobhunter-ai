from pydantic import BaseModel, Field


class WorkExperienceItem(BaseModel):
    job_title: str | None = None
    company: str | None = None
    location: str | None = None
    start_date: str | None = None
    end_date: str | None = None
    description: list[str] = Field(default_factory=list)


class EducationItem(BaseModel):
    institution: str | None = None
    degree: str | None = None
    field_of_study: str | None = None
    start_date: str | None = None
    end_date: str | None = None


class LanguageItem(BaseModel):
    language: str
    proficiency: str | None = None


class CVAnalysisResponse(BaseModel):
    full_name: str | None = None
    headline: str | None = None
    professional_summary: str | None = None
    experience_level: str | None = None
    total_experience_years: float | None = None

    skills: list[str] = Field(default_factory=list)
    suggested_job_titles: list[str] = Field(default_factory=list)
    languages: list[LanguageItem] = Field(default_factory=list)
    work_experience: list[WorkExperienceItem] = Field(
        default_factory=list
    )
    education: list[EducationItem] = Field(default_factory=list)
    certifications: list[str] = Field(default_factory=list)

    missing_or_unclear_information: list[str] = Field(
        default_factory=list
    )
