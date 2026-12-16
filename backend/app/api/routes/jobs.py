from typing import Literal
from uuid import UUID
from datetime import timezone
import time

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.core.database import get_db
from app.models.job import Job
from app.models.job_report import HiddenJob, JobReport, JobSeen
from app.models.user import User
from app.schemas.job import CoverLetterResponse, JobHideResponse, JobReportCreate, JobReportResponse, JobResponse, JobSearchResponse
from app.models.profile import UserProfile
from app.models.career import Education, WorkExperience
from app.models.resume import Resume
from app.models.application import Application
from app.schemas.job import JobMatchResponse, JobMatchSearchResponse
from app.services.job_matcher import (
    calculate_job_match,
    get_list,
    get_skill_aliases,
    normalize,
)
from app.api.deps import get_current_admin
from app.services.cover_letter import build_cover_letter
from app.tasks.job_tasks import collect_jobs_task
from app.core.celery_app import celery_app

router = APIRouter(prefix="/jobs", tags=["Jobs"])

MAX_MATCH_CANDIDATES = 400
MATCH_CACHE_TTL_SECONDS = 120
_MATCH_CACHE: dict[tuple, tuple[float, list[dict]]] = {}
SIMILAR_CACHE_TTL_SECONDS = 300
_SIMILAR_CACHE: dict[tuple, tuple[float, list[Job]]] = {}


def get_job_recency(job: Job) -> float:
    published_at = job.published_at or job.created_at
    if published_at is None:
        return 0
    if published_at.tzinfo is None:
        published_at = published_at.replace(tzinfo=timezone.utc)
    return published_at.timestamp()


def _hidden_job_ids(db: Session, user_id: UUID) -> set[UUID]:
    rows = db.query(HiddenJob.job_id).filter(HiddenJob.user_id == user_id).all()
    return {job_id for (job_id,) in rows}


def _candidate_jobs(
    db: Session, profile: UserProfile, hidden_ids: set[UUID] | None = None
) -> list[Job]:
    """Hızlı ucuz ön-skorlama ile en uygun MAX_MATCH_CANDIDATES ilanı seç.

    Tüm aktif ilanlar düz metin aramasıyla (C katmanında `in`) kabaca
    sıralanır; yalnızca ilk adaylara tam (regex'li) eşleştirme uygulanır.
    Recency'ye göre kesmek eski yüksek eşleşmeli ilanları dışarıda
    bırakıyordu; bu yüzden sıralama puana göredir.
    """
    jobs_query = db.query(Job).filter(Job.is_active.is_(True))
    if hidden_ids:
        jobs_query = jobs_query.filter(~Job.id.in_(hidden_ids))
    jobs = jobs_query.all()

    skills = get_list(profile.skills)
    alias_terms = [get_skill_aliases(skill) for skill in skills]
    titles = [normalize(t) for t in get_list(profile.target_job_titles)]
    title_words = [set(t.split()) for t in titles]

    scored: list[tuple[float, float, Job]] = []

    for job in jobs:
        text = " ".join(
            [job.title or "", " ".join(get_list(job.skills)), job.description or ""]
        ).casefold()

        hits = 0
        for aliases in alias_terms:
            for alias in aliases:
                if alias and alias in text:
                    hits += 1
                    break

        skill_score = hits / len(skills) * 100 if skills else 0

        normalized_title = normalize(job.title)
        job_words = set(normalized_title.split())
        title_score = 0.0

        for title_norm, words in zip(titles, title_words):
            if title_norm and f" {title_norm} " in f" {normalized_title} ":
                title_score = 100.0
                break
            if words:
                title_score = max(title_score, len(words & job_words) / len(words) * 100)

        cheap_score = skill_score * 0.65 + title_score * 0.35
        scored.append((cheap_score, get_job_recency(job), job))

    scored.sort(key=lambda item: (item[0], item[1]), reverse=True)

    return [job for _, _, job in scored[:MAX_MATCH_CANDIDATES]]


def _tracked_job_ids(db: Session, user_id: UUID) -> set[UUID]:
    rows = (
        db.query(Application.job_id)
        .filter(Application.user_id == user_id, Application.job_id.is_not(None))
        .all()
    )
    return {job_id for (job_id,) in rows if job_id is not None}


def _dedupe_key(job: Job) -> tuple[str, str]:
    return (normalize(job.company or job.source), normalize(job.title))


def _dedupe_items(items: list[dict]) -> list[dict]:
    seen: set[tuple[str, str]] = set()
    result = []
    for item in items:
        key = _dedupe_key(item["job"])
        if key in seen:
            continue
        seen.add(key)
        result.append(item)
    return result


def _build_match_items(db: Session, profile: UserProfile, user_id: UUID) -> list[dict]:
    jobs = _candidate_jobs(db, profile, _hidden_job_ids(db, user_id))
    items = []
    for job in jobs:
        match_data = calculate_job_match(profile, job)
        items.append({"job": job, **match_data})
    items.sort(key=lambda item: (item["match_score"], get_job_recency(item["job"])), reverse=True)
    return items


def _get_match_items(db: Session, profile: UserProfile, user_id: UUID) -> list[dict]:
    profile_key = (
        str(profile.id),
        str(getattr(profile, "updated_at", "")),
        str(profile.skills),
        str(profile.target_job_titles),
        str(profile.preferred_locations),
        str(profile.work_modes),
        str(profile.experience_level),
        str(profile.open_to_relocation),
    )
    key = (str(user_id), profile_key)
    now = time.monotonic()
    cached = _MATCH_CACHE.get(key)
    if cached and now - cached[0] < MATCH_CACHE_TTL_SECONDS:
        return cached[1]

    items = _build_match_items(db, profile, user_id)
    _MATCH_CACHE[key] = (now, items)
    # small cleanup
    if len(_MATCH_CACHE) > 200:
        stale = [k for k, v in _MATCH_CACHE.items() if now - v[0] >= MATCH_CACHE_TTL_SECONDS]
        for k in stale:
            _MATCH_CACHE.pop(k, None)
    return items


@router.get("", response_model=JobSearchResponse)
def list_jobs(
    search: str | None = Query(default=None, max_length=300),
    location: str | None = Query(default=None, max_length=250),
    work_mode: str | None = Query(default=None, max_length=100),
    employment_type: str | None = Query(default=None, max_length=100),
    source: str | None = Query(default=None, max_length=100),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    query = db.query(Job).filter(Job.is_active.is_(True))
    hidden_ids = _hidden_job_ids(db, current_user.id)
    if hidden_ids:
        query = query.filter(~Job.id.in_(hidden_ids))

    if search:
        term = f"%{search.strip()}%"
        query = query.filter(Job.title.ilike(term) | Job.company.ilike(term) | Job.description.ilike(term))
    if location:
        query = query.filter(Job.location.ilike(f"%{location.strip()}%"))
    if work_mode:
        query = query.filter(Job.work_mode.ilike(work_mode.strip()))
    if employment_type:
        query = query.filter(Job.employment_type.ilike(employment_type.strip()))
    if source:
        query = query.filter(Job.source == source.strip())

    total = query.with_entities(func.count(Job.id)).scalar() or 0
    total_pages = (total + page_size - 1) // page_size
    items = (
        query.order_by(Job.published_at.desc().nullslast(), Job.created_at.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
        .all()
    )
    return JobSearchResponse(items=items, total=total, page=page, page_size=page_size, total_pages=total_pages)


@router.get("/matches", response_model=JobMatchSearchResponse)
def list_job_matches(
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    min_score: int = Query(default=0, ge=0, le=100),
    hide_tracked: bool = Query(default=False),
    sort: str = Query(default="score", pattern="^(score|newest)$"),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    profile = db.query(UserProfile).filter(UserProfile.user_id == current_user.id).first()
    if profile is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Profile not found.")

    matched_jobs = list(_get_match_items(db, profile, current_user.id))
    if sort == "newest":
        matched_jobs.sort(key=lambda item: get_job_recency(item["job"]), reverse=True)

    if min_score > 0 or hide_tracked:
        tracked = _tracked_job_ids(db, current_user.id) if hide_tracked else set()
        filtered = []
        for item in matched_jobs:
            if item["match_score"] < min_score:
                continue
            if hide_tracked and item["job"].id in tracked:
                continue
            filtered.append(item)
        matched_jobs = filtered

    matched_jobs = _dedupe_items(matched_jobs)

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
            "suggestions": item.get("suggestions", []),
            "match_reasons": item["match_reasons"],
        })
        items.append(JobMatchResponse(**job_data))

    return JobMatchSearchResponse(items=items, total=total, page=page, page_size=page_size, total_pages=total_pages)


@router.post("/collect")
def trigger_job_collection(
    full_sync: bool = Query(default=False),
    current_admin: User = Depends(get_current_admin),
):
    task = collect_jobs_task.delay(full_sync=full_sync)
    return {"message": "Job collection queued.", "task_id": task.id, "full_sync": full_sync, "status": "queued"}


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


@router.get("/{job_id}/similar", response_model=list[JobResponse])
def get_similar_jobs(
    job_id: UUID,
    limit: int = Query(default=4, ge=1, le=10),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    job = db.query(Job).filter(Job.id == job_id, Job.is_active.is_(True)).first()
    if job is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Job not found.")

    cache_key = (str(job.id), limit, str(current_user.id))
    now = time.monotonic()
    cached = _SIMILAR_CACHE.get(cache_key)
    if cached and now - cached[0] < SIMILAR_CACHE_TTL_SECONDS:
        return cached[1]

    base_skills = {normalize(skill) for skill in get_list(job.skills)}
    base_title_words = set(normalize(job.title).split())

    candidates_query = db.query(Job).filter(
        Job.is_active.is_(True), Job.id != job.id
    )
    hidden_ids = _hidden_job_ids(db, current_user.id)
    if hidden_ids:
        candidates_query = candidates_query.filter(~Job.id.in_(hidden_ids))
    candidates = candidates_query.all()

    scored = []
    for candidate in candidates:
        candidate_skills = {normalize(skill) for skill in get_list(candidate.skills)}
        shared_skills = len(base_skills & candidate_skills)
        title_overlap = len(base_title_words & set(normalize(candidate.title).split()))
        score = shared_skills * 2 + title_overlap
        if score > 0:
            scored.append((score, get_job_recency(candidate), candidate))

    scored.sort(key=lambda item: (item[0], item[1]), reverse=True)

    seen_keys: set[tuple[str, str]] = set()
    result: list[Job] = []
    for _, _, candidate in scored:
        key = _dedupe_key(candidate)
        if key in seen_keys:
            continue
        seen_keys.add(key)
        result.append(candidate)
        if len(result) >= limit:
            break

    _SIMILAR_CACHE[cache_key] = (time.monotonic(), result)
    if len(_SIMILAR_CACHE) > 200:
        now = time.monotonic()
        stale = [
            k
            for k, v in _SIMILAR_CACHE.items()
            if now - v[0] >= SIMILAR_CACHE_TTL_SECONDS
        ]
        for k in stale:
            _SIMILAR_CACHE.pop(k, None)

    return result


@router.get("/{job_id}", response_model=JobResponse)
def get_job(
    job_id: UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    job = db.query(Job).filter(Job.id == job_id, Job.is_active.is_(True)).first()
    if job is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Job not found.")
    return job


@router.post(
    "/{job_id}/report",
    response_model=JobReportResponse,
    status_code=status.HTTP_201_CREATED,
)
def report_job(
    job_id: UUID,
    payload: JobReportCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    job = db.query(Job).filter(Job.id == job_id, Job.is_active.is_(True)).first()
    if job is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Job not found.")

    report = JobReport(
        job_id=job.id,
        user_id=current_user.id,
        reason=payload.reason,
        detail=payload.detail.strip() if payload.detail else None,
        status="open",
    )
    db.add(report)
    db.commit()
    db.refresh(report)
    return report


@router.post("/{job_id}/cover-letter", response_model=CoverLetterResponse)
def create_cover_letter(
    job_id: UUID,
    language: Literal["en", "tr"] = Query(default="en"),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    job = db.query(Job).filter(Job.id == job_id, Job.is_active.is_(True)).first()
    if job is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Job not found.")

    profile = (
        db.query(UserProfile).filter(UserProfile.user_id == current_user.id).first()
    )
    if profile is None:
        profile = UserProfile(user_id=current_user.id)
        db.add(profile)
        db.commit()
        db.refresh(profile)

    experiences = (
        db.query(WorkExperience)
        .filter(WorkExperience.user_id == current_user.id)
        .order_by(WorkExperience.sort_order.asc(), WorkExperience.created_at.desc())
        .limit(3)
        .all()
    )
    educations = (
        db.query(Education)
        .filter(Education.user_id == current_user.id)
        .order_by(Education.sort_order.asc(), Education.created_at.desc())
        .limit(2)
        .all()
    )
    latest_resume = (
        db.query(Resume)
        .filter(Resume.user_id == current_user.id)
        .order_by(Resume.created_at.desc())
        .first()
    )
    resume_text = latest_resume.extracted_text if latest_resume else None

    match_data = calculate_job_match(profile, job)
    return CoverLetterResponse(
        cover_letter=build_cover_letter(
            profile,
            job,
            match_data,
            language=language,
            experiences=experiences,
            educations=educations,
            resume_text=resume_text,
        )
    )




@router.post("/{job_id}/seen")
def mark_job_seen(
    job_id: UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    job = db.query(Job).filter(Job.id == job_id).first()
    if job is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Job not found.")
    existing = db.query(JobSeen).filter(JobSeen.user_id == current_user.id, JobSeen.job_id == job_id).first()
    if existing is None:
        db.add(JobSeen(user_id=current_user.id, job_id=job_id))
        db.commit()
    return {"ok": True}


@router.get("/seen/ids")
def list_seen_job_ids(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    rows = db.query(JobSeen.job_id).filter(JobSeen.user_id == current_user.id).order_by(JobSeen.seen_at.desc()).limit(1000).all()
    return {"ids": [str(r[0]) for r in rows]}
@router.post("/{job_id}/hide", response_model=JobHideResponse)
def hide_job(
    job_id: UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    job = db.query(Job).filter(Job.id == job_id, Job.is_active.is_(True)).first()
    if job is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Job not found.")

    existing = (
        db.query(HiddenJob)
        .filter(HiddenJob.user_id == current_user.id, HiddenJob.job_id == job.id)
        .first()
    )
    if existing is None:
        db.add(HiddenJob(user_id=current_user.id, job_id=job.id))
        db.commit()
    return JobHideResponse(hidden=True)
