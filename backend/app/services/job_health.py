"""Bozuk/kapali ilanlari tespit eder (best-effort)."""

from __future__ import annotations

import logging
from datetime import datetime, timezone

import httpx
from sqlalchemy.orm import Session

from app.models.job import Job

logger = logging.getLogger(__name__)

DEAD_STATUSES = {404, 410}
MAX_PER_RUN = 80
TIMEOUT_SECONDS = 8.0


def deactivate_broken_jobs(db: Session) -> dict:
    """Aktif ilanlardan bir bolumu kontrol eder; kesin olu olanlari pasife alir."""
    jobs = (
        db.query(Job)
        .filter(Job.is_active.is_(True), Job.application_url.is_not(None))
        .order_by(Job.updated_at.asc())
        .limit(MAX_PER_RUN)
        .all()
    )

    checked = 0
    deactivated = 0

    with httpx.Client(
        timeout=TIMEOUT_SECONDS,
        follow_redirects=True,
        headers={"User-Agent": "JobHunterAI-LinkCheck/1.0"},
    ) as client:
        for job in jobs:
            url = (job.application_url or "").strip()
            if not url.startswith("http"):
                continue
            checked += 1
            try:
                response = client.head(url)
                status_code = response.status_code
                if status_code == 405 or status_code >= 500:
                    response = client.get(url)
                    status_code = response.status_code
            except Exception:
                # Ag hatasi / timeout: ilani pasife alma.
                continue

            if status_code in DEAD_STATUSES:
                job.is_active = False
                job.updated_at = datetime.now(timezone.utc)
                deactivated += 1
                logger.info("Dead job deactivated (%s): %s", status_code, url)

    db.commit()
    return {"checked": checked, "deactivated": deactivated}
