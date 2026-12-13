from uuid import UUID
from datetime import timezone
import re

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func, or_
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.core.database import get_db
from app.models.job import Job
from app.models.user import User
from app.schemas.job import JobResponse, JobSearchResponse
from app.models.profile import UserProfile
from app.schemas.job import JobMatchResponse, JobMatchSearchResponse
from app.services.job_matcher import calculate_job_match, get_list, normalize
from app.api.deps import get_current_admin
from app.tasks.job_tasks import collect_jobs_task
from app.core.celery_app import celery_app

router = APIRouter(prefix="/jobs", tags=["Jobs"])

MAX_MATCH_CANDIDATES = 2000


def get_job_recency(job: Job) -> float:
    published_at = job.published_at or job.created_at

    if published_at is None:
        return 0

    if published_at.tzinfo is None:
        published_at = published_at.replace(tzinfo=timezone.utc)

    return published_at.timestamp()


def _match_keywords(profile: UserProfile) -> list[str]:
    raw = get_list(profile.target_job_titles) + get_list(profile.skills)
    keywords: list[str] = []
    seen: set[str] = set()

    for value in raw:
        for token in re.split(r"[^a-z0-9+#.]+", normalize(value)):
            if len(token) < 3 or token in seen:
                continue
            seen.add(token)
            keywords.append(token)

    return keywords[:12]


def _candidate_jobs(db: Session, profile: UserProfile) -> list[Job]:
    query = db.query(Job).filter(Job.is_active.is_(True))
    keywords = _match_keywords(profile)

    if keywords:
        filters = []
        for keyword in keywords:
            term = f"%{keyword}%"
            filters.append(Job.title.ilike(term))
            filters.append(Job.description.ilike(term))
        query = query.filter(or_(*filters))

    return (
        query.order_by(
            Job.published_at.desc().nullslast(),
            Job.created_at.desc(),
        )
        .limit(MAX_MATCH_CANDIDATES)
        .all()
    )


@router.get("", response_model=JobSearchResponse)
def list_jobs(
    search: str | None = Query(default=None, max_length=300),
    location: str | None = Query(default=None, max_length=250),
    work_mode: str | None = Query(default=None, max_length=100),
    employment_type: str | None = Query(default=None, max_length=100),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    query = db.query(Job).filter(Job.is_active.is_(True))

    if search:
        term = f"%{search.strip()}%"
        query = query.filter(
            Job.title.ilike(term)
            | Job.company.ilike(term)
            | Job.description.ilike(term)
        )

    if location:
        query = query.filter(Job.location.ilike(f"%{location.strip()}%"))

    if work_mode:
        query = query.filter(Job.work_mode.ilike(work_mode.strip()))

    if employment_type:
        query = query.filter(
            Job.employment_type.ilike(employment_type.strip())
        )

    total = query.with_entities(func.count(Job.id)).scalar() or 0
    total_pages = (total + page_size - 1) // page_size

    items = (
        query.order_by(
            Job.published_at.desc().nullslast(),
            Job.created_at.desc(),
        )
        .offset((page - 1) * page_size)
        .limit(page_size)
        .all()
    )

    return JobSearchResponse(
        items=items,
        total=total,
        page=page,
        page_size=page_size,
        total_pages=total_pages,
    )


@router.get("/matches", response_model=JobMatchSearchResponse)
def list_job_matches(
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    profile = (
        db.query(UserProfile)
        .filter(UserProfile.user_id == current_user.id)
        .first()
    )

    if profile is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Profile not found.",
        )

    jobs = _candidate_jobs(db, profile)
    matched_jobs = []

    for job in jobs:
        match_data = calculate_job_match(profile, job)
        matched_jobs.append({"job": job, **match_data})

    matched_jobs.sort(
        key=lambda item: (
            item["match_score"],
            get_job_recency(item["job"]),
        ),
        reverse=True,
    )

    total = len(matched_jobs)
    total_pages = (total + page_size - 1) // page_size
    start = (page - 1) * page_size
    end = start + page_size

    items = []
    for item in matched_jobs[start:end]:
        job_data = JobResponse.model_validate(item["job"]).model_dump()
        job_data.update({
            "match_score": item["match_score"],
            "matched_skills": item["matched_skills"],
            "missing_skills": item["missing_skills"],
            "match_reasons": item["match_reasons"],
        })
        items.append(JobMatchResponse(**job_data))

    return JobMatchSearchResponse(
        items=items,
        total=total,
        page=page,
        page_size=page_size,
        total_pages=total_pages,
    )


@router.post("/collect")
def trigger_job_collection(
    full_sync: bool = Query(default=False),
    current_admin: User = Depends(get_current_admin),
):
    task = collect_jobs_task.delay(full_sync=full_sync)
    return {
        "message": "Job collection queued.",
        "task_id": task.id,
        "full_sync": full_sync,
        "status": "queued",
    }


@router.get("/collect/{task_id}")
def get_collection_task_status(
    task_id: str,
    current_admin: User = Depends(get_current_admin),
):
    task = celery_app.AsyncResult(task_id)
    response = {"task_id": task_id, "status": task.status}

    if task.successful():
        response["result"] = task.result
    elif task.failed():
        response["error"] = str(task.result)

    return response


@router.get("/{job_id}", response_model=JobResponse)
def get_job(
    job_id: UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    job = (
        db.query(Job)
        .filter(Job.id == job_id, Job.is_active.is_(True))
        .first()
    )

    if job is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Job not found.",
        )

    return job
