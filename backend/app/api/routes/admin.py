from datetime import datetime, timedelta, timezone
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.api.deps import get_current_admin
from app.core.database import get_db
from app.models.job import Job
from app.models.job_report import JobReport
from app.models.source_sync import SourceSyncState
from app.models.source_sync_event import SourceSyncEvent
from app.models.user import User
from app.schemas.admin import (
    DailyJobCountResponse,
    SourceListResponse,
    SourceStatusResponse,
    SourceSyncEventResponse,
)
from app.schemas.job import AdminJobReportResponse, ReportResolveRequest
from app.services.job_collector import get_source_names, get_sources
from app.tasks.job_tasks import collect_jobs_task, deactivate_broken_jobs_task

router = APIRouter(prefix="/admin", tags=["Admin"])

RECENT_EVENT_LIMIT = 10


def _source_names(db: Session) -> list[str]:
    names = set(get_source_names())
    names.update(name for (name,) in db.query(SourceSyncState.source).all())
    names.update(name for (name,) in db.query(Job.source).distinct().all())
    return sorted(names)


def _job_counts(db: Session) -> tuple[dict[str, int], dict[str, int]]:
    total_counts = dict(
        db.query(Job.source, func.count(Job.id)).group_by(Job.source).all()
    )
    active_counts = dict(
        db.query(Job.source, func.count(Job.id))
        .filter(Job.is_active.is_(True))
        .group_by(Job.source)
        .all()
    )
    return total_counts, active_counts


def _consecutive_failures(events: list[SourceSyncEvent]) -> int:
    failures = 0
    for event in events:
        if event.status == "failed":
            failures += 1
        elif event.status == "success":
            break
    return failures


def _success_rate_24h(db: Session, source_name: str) -> tuple[float | None, int]:
    since = datetime.now(timezone.utc) - timedelta(hours=24)
    events = (
        db.query(SourceSyncEvent.status)
        .filter(
            SourceSyncEvent.source == source_name,
            SourceSyncEvent.started_at >= since,
            SourceSyncEvent.status.in_(["success", "failed"]),
        )
        .all()
    )

    total = len(events)
    if total == 0:
        return None, 0

    success = sum(1 for (status,) in events if status == "success")
    return round(success / total * 100, 1), total


@router.get("/sources", response_model=SourceListResponse)
def list_sources(
    db: Session = Depends(get_db),
    current_admin=Depends(get_current_admin),
):
    states = {
        state.source: state for state in db.query(SourceSyncState).all()
    }
    total_counts, active_counts = _job_counts(db)
    supports_full = {source.name: source.supports_full_sync for source in get_sources()}
    items = []

    for source_name in _source_names(db):
        state = states.get(source_name)
        events = (
            db.query(SourceSyncEvent)
            .filter(SourceSyncEvent.source == source_name)
            .order_by(SourceSyncEvent.started_at.desc())
            .limit(RECENT_EVENT_LIMIT)
            .all()
        )
        success_rate, runs_24h = _success_rate_24h(db, source_name)

        items.append(
            SourceStatusResponse(
                source=source_name,
                last_attempt_at=state.last_attempt_at if state else None,
                last_successful_full_sync_at=(
                    state.last_successful_full_sync_at if state else None
                ),
                supports_full_sync=supports_full.get(source_name, False),
                last_status=state.last_status if state else None,
                last_error=state.last_error if state else None,
                last_jobs_count=state.last_jobs_count if state else 0,
                active_jobs=active_counts.get(source_name, 0),
                total_jobs=total_counts.get(source_name, 0),
                consecutive_failures=_consecutive_failures(events),
                success_rate_24h=success_rate,
                runs_24h=runs_24h,
                events=[
                    SourceSyncEventResponse.model_validate(event)
                    for event in events
                ],
            )
        )

    return SourceListResponse(items=items)


@router.post("/sources/{source}/sync")
def sync_source(
    source: str,
    full_sync: bool = Query(default=False),
    current_admin=Depends(get_current_admin),
):
    if source not in set(get_source_names()):
        raise HTTPException(status_code=404, detail="Source not found.")

    task = collect_jobs_task.delay(full_sync=full_sync, source_name=source)

    return {
        "message": "Source sync queued.",
        "task_id": task.id,
        "source": source,
        "full_sync": full_sync,
        "status": "queued",
    }


@router.get(
    "/sources/{source}/events",
    response_model=list[SourceSyncEventResponse],
)
def list_source_events(
    source: str,
    limit: int = Query(default=50, ge=1, le=200),
    db: Session = Depends(get_db),
    current_admin=Depends(get_current_admin),
):
    events = (
        db.query(SourceSyncEvent)
        .filter(SourceSyncEvent.source == source)
        .order_by(SourceSyncEvent.started_at.desc())
        .limit(limit)
        .all()
    )

    return [SourceSyncEventResponse.model_validate(event) for event in events]


@router.get("/jobs/daily", response_model=list[DailyJobCountResponse])
def daily_job_counts(
    days: int = Query(default=7, ge=1, le=30),
    db: Session = Depends(get_db),
    current_admin=Depends(get_current_admin),
):
    today = datetime.now(timezone.utc).date()
    start_date = today - timedelta(days=days - 1)
    start_dt = datetime(start_date.year, start_date.month, start_date.day, tzinfo=timezone.utc)

    rows = (
        db.query(
            func.date_trunc("day", Job.created_at).label("day"),
            func.count(Job.id),
        )
        .filter(Job.created_at >= start_dt)
        .group_by("day")
        .all()
    )

    counts: dict = {}
    for day_value, count in rows:
        if day_value is None:
            continue
        counts[day_value.date()] = count

    return [
        DailyJobCountResponse(
            date=start_date + timedelta(days=offset),
            count=counts.get(start_date + timedelta(days=offset), 0),
        )
        for offset in range(days)
    ]


@router.post("/jobs/purge-passive")
def purge_passive_jobs(
    days: int = Query(default=30, ge=1, le=365),
    db: Session = Depends(get_db),
    current_admin=Depends(get_current_admin),
):
    cutoff = datetime.now(timezone.utc) - timedelta(days=days)

    deleted = (
        db.query(Job)
        .filter(
            Job.is_active.is_(False),
            Job.last_seen_at < cutoff,
        )
        .delete(synchronize_session=False)
    )

    db.commit()

    return {"deleted": deleted, "days": days}


@router.get("/reports", response_model=list[AdminJobReportResponse])
def list_reports(
    status_filter: str = Query(default="open", alias="status"),
    db: Session = Depends(get_db),
    current_admin=Depends(get_current_admin),
):
    query = db.query(JobReport)
    if status_filter != "all":
        query = query.filter(JobReport.status == status_filter)

    reports = query.order_by(JobReport.created_at.desc()).limit(100).all()
    result = []
    for report in reports:
        job = db.query(Job).filter(Job.id == report.job_id).first()
        reporter = db.query(User).filter(User.id == report.user_id).first()
        result.append(
            AdminJobReportResponse(
                id=report.id,
                job_id=report.job_id,
                job_title=job.title if job else "(silinmis ilan)",
                company=job.company if job else "-",
                reporter_email=reporter.email if reporter else "-",
                reason=report.reason,
                detail=report.detail,
                status=report.status,
                created_at=report.created_at,
            )
        )
    return result


@router.post("/reports/{report_id}/resolve", response_model=AdminJobReportResponse)
def resolve_report(
    report_id: UUID,
    payload: ReportResolveRequest,
    db: Session = Depends(get_db),
    current_admin=Depends(get_current_admin),
):
    report = (
        db.query(JobReport).filter(JobReport.id == report_id).first()
    )
    if report is None:
        raise HTTPException(status_code=404, detail="Report not found.")

    if payload.action == "deactivate":
        job = db.query(Job).filter(Job.id == report.job_id).first()
        if job is not None:
            job.is_active = False
        report.status = "actioned"
    else:
        report.status = "dismissed"

    db.commit()
    db.refresh(report)

    job = db.query(Job).filter(Job.id == report.job_id).first()
    reporter = db.query(User).filter(User.id == report.user_id).first()
    return AdminJobReportResponse(
        id=report.id,
        job_id=report.job_id,
        job_title=job.title if job else "(silinmis ilan)",
        company=job.company if job else "-",
        reporter_email=reporter.email if reporter else "-",
        reason=report.reason,
        detail=report.detail,
        status=report.status,
        created_at=report.created_at,
    )


@router.post("/jobs/{job_id}/deactivate")
def deactivate_job(
    job_id: UUID,
    db: Session = Depends(get_db),
    current_admin=Depends(get_current_admin),
):
    job = db.query(Job).filter(Job.id == job_id).first()
    if job is None:
        raise HTTPException(status_code=404, detail="Job not found.")

    job.is_active = False
    db.commit()
    return {"job_id": str(job.id), "is_active": False}


@router.post("/jobs/broken-link-check")
def run_broken_link_check(current_admin=Depends(get_current_admin)):
    task = deactivate_broken_jobs_task.delay()
    return {"message": "Broken link check queued.", "task_id": task.id, "status": "queued"}
