from celery import Celery
from celery.schedules import crontab

from app.core.config import settings


celery_app = Celery(
    "jobhunter",
    broker=settings.redis_url,
    backend=settings.redis_url,
    include=["app.tasks.job_tasks"],
)

celery_app.conf.update(
    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",
    timezone="UTC",
    enable_utc=True,
    task_track_started=True,
    task_acks_late=True,
    worker_prefetch_multiplier=1,
    beat_schedule={
        "collect-jobs-every-30-minutes": {
            "task": "app.tasks.job_tasks.collect_jobs_task",
            "schedule": 1800.0,
            "kwargs": {"full_sync": False},
        },
        "full-job-sync-daily": {
            "task": "app.tasks.job_tasks.collect_jobs_task",
            "schedule": crontab(hour=3, minute=0),
            "kwargs": {"full_sync": True},
        },
        "follow-up-reminders-daily": {
            "task": "app.tasks.job_tasks.follow_up_reminders_task",
            "schedule": crontab(hour=9, minute=0),
        },
        "deactivate-broken-jobs-daily": {
            "task": "app.tasks.job_tasks.deactivate_broken_jobs_task",
            "schedule": crontab(hour=4, minute=30),
        },
    },
)
