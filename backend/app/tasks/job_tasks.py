import asyncio

from app.core.celery_app import celery_app
from app.core.database import SessionLocal
from app.services.job_collector import collect_jobs
from app.services.notifications import create_follow_up_reminders


@celery_app.task(
    name="app.tasks.job_tasks.collect_jobs_task",
    bind=True,
    max_retries=2,
)
def collect_jobs_task(self, full_sync: bool = False, source_name: str | None = None):
    db = SessionLocal()

    try:
        result = asyncio.run(
            collect_jobs(
                db=db,
                full_sync=full_sync,
                source_name=source_name,
            )
        )

        if result.get("failed_sources"):
            raise RuntimeError(
                f"Job collection failed: {result['failed_sources']}"
            )

        return {
            "status": "completed",
            "full_sync": full_sync,
            "source_name": source_name,
            **result,
        }

    except Exception as exc:
        db.rollback()
        raise self.retry(exc=exc, countdown=60)

    finally:
        db.close()


@celery_app.task(
    name="app.tasks.job_tasks.follow_up_reminders_task",
    bind=True,
    max_retries=1,
)
def follow_up_reminders_task(self):
    db = SessionLocal()
    try:
        created = create_follow_up_reminders(db)
        return {"status": "completed", "created": created}
    except Exception as exc:
        db.rollback()
        raise self.retry(exc=exc, countdown=120)
    finally:
        db.close()

from app.services.job_health import deactivate_broken_jobs


@celery_app.task(
    name="app.tasks.job_tasks.deactivate_broken_jobs_task",
    bind=True,
    max_retries=1,
)
def deactivate_broken_jobs_task(self):
    db = SessionLocal()
    try:
        result = deactivate_broken_jobs(db)
        return {"status": "completed", **result}
    except Exception as exc:
        db.rollback()
        raise self.retry(exc=exc, countdown=300)
    finally:
        db.close()
