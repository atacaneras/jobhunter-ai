from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.api.deps import get_current_admin
from app.core.database import get_db
from app.models.job import Job
from app.models.source_sync import SourceSyncState
from app.models.source_sync_event import SourceSyncEvent
from app.schemas.admin import (
    SourceListResponse,
    SourceStatusResponse,
    SourceSyncEventResponse,
)
from app.services.job_collector import get_source_names
from app.tasks.job_tasks import collect_jobs_task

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
