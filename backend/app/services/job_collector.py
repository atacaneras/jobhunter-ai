from datetime import datetime, timedelta, timezone

from sqlalchemy.orm import Session

from app.models.job import Job
from app.models.source_sync import SourceSyncState
from app.models.source_sync_event import SourceSyncEvent
from app.services.job_sources.arbeitnow import ArbeitnowSource
from app.services.job_sources.ashby import AshbySource
from app.services.job_sources.himalayas import HimalayasSource
from app.services.job_sources.isbul import IsbulSource
from app.services.job_sources.jobicy import JobicySource
from app.services.job_sources.remoteok import RemoteOKSource
from app.services.job_sources.remotive import RemotiveSource
from app.services.job_sources.weworkremotely import WeWorkRemotelySource
from app.services.job_sources.workingnomads import WorkingNomadsSource
from app.services.job_sources.base import JobSource
from app.services.job_matcher import normalize

EVENT_RETENTION_DAYS = 30


def get_sources() -> list[JobSource]:
    return [
        ArbeitnowSource(),
        RemoteOKSource(),
        HimalayasSource(),
        JobicySource(),
        WeWorkRemotelySource(),
        RemotiveSource(),
        WorkingNomadsSource(),
        AshbySource(),
        IsbulSource(),
    ]


def get_source_names() -> list[str]:
    return [source.name for source in get_sources()]


_COMPANY_SUFFIXES = {
    "inc", "incorporated", "ltd", "limited", "llc", "gmbh", "corp", "corporation",
    "co", "company", "technologies", "technology", "solutions", "labs", "studio",
}
_TITLE_NOISE = {
    "remote", "hybrid", "onsite", "on-site", "full-time", "part-time", "contract",
    "mfd", "fmd", "mw", "wd", "mwd",
}


def _dedupe_norm(value: str | None) -> str:
    text = normalize(value or "")
    text = "".join(char if char.isalnum() or char == " " else " " for char in text)
    return " ".join(text.split())


def _dedupe_company(value: str | None) -> str:
    parts = [p for p in _dedupe_norm(value).split() if p not in _COMPANY_SUFFIXES]
    return " ".join(parts) or _dedupe_norm(value)


def _dedupe_title(value: str | None) -> str:
    parts = [p for p in _dedupe_norm(value).split() if p not in _TITLE_NOISE]
    return " ".join(parts) or _dedupe_norm(value)


def find_cross_source_duplicate(existing: list[Job], data: dict) -> Job | None:
    """Ayni ilan baska kaynaktan geldiyse mevcut kaydi dondurur.

    Eslesme: normalize edilmis (sirket, baslik) ayni ve
    (ikisi de remote) ya da konumlar da ayni olmali. Boylece ayni
    unvanli farkli sehirdeki gercek farkli ilanlar birlestirilmez.
    """
    norm_company = _dedupe_company(data.get("company") or "")
    norm_title = _dedupe_title(data.get("title") or "")

    if not norm_company or not norm_title:
        return None

    work_mode = (data.get("work_mode") or "").casefold()
    norm_location = _dedupe_norm(data.get("location") or "")

    for job in existing:
        if job.source == data.get("source"):
            continue
        if _dedupe_company(job.company or "") != norm_company:
            continue
        if _dedupe_title(job.title or "") != norm_title:
            continue
        job_work_mode = (job.work_mode or "").casefold()
        if work_mode == "remote" and job_work_mode == "remote":
            return job
        if norm_location and _dedupe_norm(job.location or "") == norm_location:
            return job

    return None


def _get_or_create_state(db: Session, source_name: str) -> SourceSyncState:
    state = db.get(SourceSyncState, source_name)

    if state is None:
        state = SourceSyncState(source=source_name)
        db.add(state)

    return state


def _start_event(
    db: Session,
    source_name: str,
    now: datetime,
) -> SourceSyncEvent:
    event = SourceSyncEvent(
        source=source_name,
        status="running",
        started_at=now,
    )

    db.add(event)
    db.commit()
    db.refresh(event)

    return event


def _finish_event(
    event: SourceSyncEvent,
    status: str,
    jobs_count: int = 0,
    error: str | None = None,
) -> None:
    finished_at = datetime.now(timezone.utc)

    event.status = status
    event.error = error
    event.jobs_count = jobs_count
    event.finished_at = finished_at

    if event.started_at is not None:
        started_at = event.started_at

        if started_at.tzinfo is None:
            started_at = started_at.replace(tzinfo=timezone.utc)

        event.duration_ms = int(
            (finished_at - started_at).total_seconds() * 1000
        )


def mark_source_failed(
    db: Session,
    source_name: str,
    error: str,
    event: SourceSyncEvent | None = None,
) -> None:
    state = _get_or_create_state(db, source_name)

    state.last_status = "failed"
    state.last_error = error

    if event is not None:
        _finish_event(event, "failed", error=error)

    db.commit()


def cleanup_old_events(db: Session, source_name: str) -> None:
    cutoff = datetime.now(timezone.utc) - timedelta(days=EVENT_RETENTION_DAYS)

    (
        db.query(SourceSyncEvent)
        .filter(
            SourceSyncEvent.source == source_name,
            SourceSyncEvent.started_at < cutoff,
        )
        .delete(synchronize_session=False)
    )


async def collect_jobs(
    db: Session,
    query: str = "",
    location: str | None = None,
    page: int = 1,
    full_sync: bool = False,
    source_name: str | None = None,
) -> dict:
    created_count = 0
    updated_count = 0
    missing_count = 0
    duplicate_count = 0
    active_jobs_cache: list[Job] | None = None
    failed_sources = []

    sources = get_sources()

    if source_name is not None:
        sources = [source for source in sources if source.name == source_name]

        if not sources:
            raise ValueError(f"Unknown source: {source_name}")

    for source in sources:
        now = datetime.now(timezone.utc)

        state = _get_or_create_state(db, source.name)
        state.last_attempt_at = now
        state.last_status = "running"
        state.last_error = None
        db.commit()

        event = _start_event(db, source.name, now)
        source_full_sync = full_sync and source.supports_full_sync

        try:
            jobs = await source.search(
                query="" if source_full_sync else query,
                location=None if source_full_sync else location,
                page=1 if source_full_sync else page,
                max_pages=None
                if source_full_sync
                else (source.full_sync_pages if full_sync else 1),
            )

            if source_full_sync and not jobs.complete:
                error = "Full source scan was incomplete."
                mark_source_failed(db, source.name, error, event)
                failed_sources.append({"source": source.name, "error": error})
                continue

        except Exception as exc:
            error = str(exc)
            mark_source_failed(db, source.name, error, event)
            failed_sources.append({"source": source.name, "error": error})
            continue

        if source_full_sync and not jobs.jobs:
            existing_count = (
                db.query(Job)
                .filter(Job.source == source.name)
                .count()
            )

            if existing_count > 0:
                error = (
                    "Full scan returned zero jobs. "
                    "Existing jobs were preserved."
                )
                mark_source_failed(db, source.name, error, event)
                failed_sources.append({"source": source.name, "error": error})
                continue

        now = datetime.now(timezone.utc)
        seen_source_ids = set()
        seen_urls = set()
        processed_source_ids = set()
        processed_urls = set()

        try:
            for job_data in jobs.jobs:
                job_source_id = job_data.source_job_id
                application_url = str(job_data.application_url)

                if (
                    (job_source_id and job_source_id in processed_source_ids)
                    or application_url in processed_urls
                ):
                    continue

                if job_source_id:
                    processed_source_ids.add(job_source_id)
                processed_urls.add(application_url)

                data = job_data.model_dump()
                data["application_url"] = application_url

                if job_source_id:
                    seen_source_ids.add(job_source_id)
                seen_urls.add(application_url)

                existing_job = None

                if job_source_id:
                    existing_job = (
                        db.query(Job)
                        .filter(
                            Job.source == source.name,
                            Job.source_job_id == job_source_id,
                        )
                        .first()
                    )

                if existing_job is None:
                    existing_job = (
                        db.query(Job)
                        .filter(
                            Job.source == source.name,
                            Job.application_url == application_url,
                        )
                        .first()
                    )

                if existing_job:
                    for key, value in data.items():
                        setattr(existing_job, key, value)

                    existing_job.last_seen_at = now
                    existing_job.missing_count = 0
                    existing_job.is_active = True
                    updated_count += 1
                else:
                    if active_jobs_cache is None:
                        active_jobs_cache = (
                            db.query(Job).filter(Job.is_active.is_(True)).all()
                        )

                    if find_cross_source_duplicate(active_jobs_cache, data) is not None:
                        duplicate_count += 1
                        continue

                    new_job = Job(
                        **data,
                        last_seen_at=now,
                        missing_count=0,
                    )
                    db.add(new_job)
                    active_jobs_cache.append(new_job)
                    created_count += 1

            if source_full_sync:
                existing_jobs = (
                    db.query(Job)
                    .filter(
                        Job.source == source.name,
                        Job.is_active.is_(True),
                    )
                    .all()
                )

                for existing in existing_jobs:
                    if (
                        existing.source_job_id in seen_source_ids
                        or existing.application_url in seen_urls
                    ):
                        existing.missing_count = 0
                        continue

                    existing.missing_count += 1
                    missing_count += 1

                    if existing.missing_count >= 3:
                        existing.is_active = False

            # Snapshot kaynaklar: 30 gündür görülmeyen ilan pasifleşir.
            if full_sync and not source_full_sync:
                cutoff = now - timedelta(days=30)
                stale_jobs = (
                    db.query(Job)
                    .filter(
                        Job.source == source.name,
                        Job.is_active.is_(True),
                        Job.last_seen_at < cutoff,
                    )
                    .all()
                )
                for stale in stale_jobs:
                    stale.is_active = False
                    missing_count += 1

            state = _get_or_create_state(db, source.name)
            state.last_status = "success"
            state.last_error = None
            state.last_jobs_count = len(jobs.jobs)

            if source_full_sync:
                state.last_successful_full_sync_at = now

            _finish_event(event, "success", jobs_count=len(jobs.jobs))
            cleanup_old_events(db, source.name)
            db.commit()

        except Exception as exc:
            db.rollback()
            error = str(exc)
            mark_source_failed(db, source.name, error, event)
            raise

    try:
        from app.services.notifications import notify_saved_searches

        notify_saved_searches(db)
    except Exception:
        db.rollback()

    return {
        "created": created_count,
        "updated": updated_count,
        "missing": missing_count,
        "duplicates": duplicate_count,
        "failed_sources": failed_sources,
    }
