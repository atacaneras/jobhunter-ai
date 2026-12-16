"""Kayitli arama eslesmeleri ve takip hatirlatmalari -> bildirimler."""

from datetime import datetime, timedelta, timezone

from sqlalchemy.orm import Session

from app.models.application import Application
from app.models.job import Job
from app.models.profile import UserProfile
from app.models.saved_search import Notification, SavedSearch
from app.models.user import User
from app.services.email import email_configured, send_email
from app.services.job_matcher import calculate_job_match

CLOSED_STATUSES = ("rejected", "withdrawn")


def _matches_criteria(job: Job, criteria: dict, profile: UserProfile | None) -> bool:
    query = str(criteria.get("q") or "").strip().casefold()
    if query:
        haystack = " ".join(
            [job.title or "", job.company or "", job.description or ""]
        ).casefold()
        if query not in haystack:
            return False

    location = str(criteria.get("location") or "").strip().casefold()
    if location and location not in (job.location or "").casefold():
        return False

    work_mode = str(criteria.get("work_mode") or "").strip().casefold()
    if work_mode and work_mode != (job.work_mode or "").casefold():
        return False

    employment_type = str(criteria.get("type") or "").strip().casefold()
    if employment_type and employment_type != (job.employment_type or "").casefold():
        return False

    source = str(criteria.get("source") or "").strip()
    if source and source != job.source:
        return False

    min_score = criteria.get("min_score") or criteria.get("min") or 0
    try:
        min_score = int(min_score)
    except (TypeError, ValueError):
        min_score = 0

    if min_score > 0:
        if profile is None:
            return False
        score = calculate_job_match(profile, job).get("match_score", 0)
        if score < min_score:
            return False

    return True


def notify_saved_searches(db: Session) -> int:
    """Her kayitli arama icin son kontrolunden beri gelen yeni ilanlari bildirir."""
    now = datetime.now(timezone.utc)
    searches = db.query(SavedSearch).all()
    created = 0
    mail_lines: dict[str, list[str]] = {}
    profiles: dict[str, UserProfile | None] = {}

    for search in searches:
        if not search.notify_in_app and not search.notify_email:
            search.last_checked_at = now
            continue

        # Gunluk ozet: ayni gun icinde tekrar bildirim gonderme.
        if search.frequency == "daily" and search.last_checked_at:
            last = search.last_checked_at
            if last.tzinfo is None:
                last = last.replace(tzinfo=timezone.utc)
            if last.date() >= now.date():
                continue

        since = search.last_checked_at or search.created_at
        criteria = search.criteria or {}

        profile = None
        if criteria.get("min_score") or criteria.get("min"):
            if str(search.user_id) not in profiles:
                profiles[str(search.user_id)] = (
                    db.query(UserProfile)
                    .filter(UserProfile.user_id == search.user_id)
                    .first()
                )
            profile = profiles[str(search.user_id)]

        jobs = (
            db.query(Job)
            .filter(Job.is_active.is_(True), Job.created_at > since)
            .order_by(Job.created_at.asc())
            .limit(100)
            .all()
        )

        for job in jobs:
            if not _matches_criteria(job, criteria, profile):
                continue
            if search.notify_in_app:
                db.add(
                    Notification(
                        user_id=search.user_id,
                        kind="saved_search",
                        title=f"Yeni eşleşme: {job.title}",
                        body=f"{job.company}" + (f" · {job.location}" if job.location else ""),
                        payload={
                            "saved_search_id": str(search.id),
                            "job_id": str(job.id),
                        },
                        is_read=False,
                    )
                )
                created += 1
            if search.notify_email:
                mail_lines.setdefault(str(search.user_id), []).append(
                    f"- {job.title} ({job.company})"
                )

        search.last_checked_at = now

    db.commit()

    if email_configured() and mail_lines:
        for user_id, lines in mail_lines.items():
            user = db.query(User).filter(User.id == user_id).first()
            if user is not None:
                send_email(
                    user.email,
                    "JobHunter AI: Kayitli aramaniza uygun yeni ilanlar var",
                    "Kayitli aramana uygun yeni ilanlar:\n\n" + "\n".join(lines),
                )

    return created


def create_follow_up_reminders(db: Session) -> int:
    """Takip tarihi yakinlasmis basvurular icin hatirlatma bildirimi uretir."""
    now = datetime.now(timezone.utc)
    window_start = now - timedelta(days=3)
    window_end = now + timedelta(hours=24)
    dedupe_since = now - timedelta(hours=20)

    applications = (
        db.query(Application)
        .filter(
            Application.follow_up_at.is_not(None),
            Application.follow_up_at >= window_start,
            Application.follow_up_at <= window_end,
            ~Application.status.in_(CLOSED_STATUSES),
        )
        .all()
    )

    recent = (
        db.query(Notification)
        .filter(
            Notification.kind == "follow_up",
            Notification.created_at > dedupe_since,
        )
        .all()
    )
    reminded: set[tuple[str, str]] = {
        (str(item.user_id), str((item.payload or {}).get("application_id")))
        for item in recent
    }

    created = 0
    mail_lines: dict[str, list[str]] = {}

    for application in applications:
        key = (str(application.user_id), str(application.id))
        if key in reminded:
            continue

        job = (
            db.query(Job).filter(Job.id == application.job_id).first()
            if application.job_id
            else None
        )
        title_text = job.title if job else "Basvurun"
        company_text = job.company if job else ""
        due_text = application.follow_up_at.strftime("%d.%m.%Y")

        db.add(
            Notification(
                user_id=application.user_id,
                kind="follow_up",
                title=f"Takip zamani: {title_text}",
                body=f"{company_text} · Takip tarihi: {due_text}".strip(" ·"),
                payload={"application_id": str(application.id)},
                is_read=False,
            )
        )
        created += 1
        mail_lines.setdefault(str(application.user_id), []).append(
            f"- {title_text} ({company_text}) - takip tarihi {due_text}"
        )

    db.commit()

    if email_configured() and mail_lines:
        for user_id, lines in mail_lines.items():
            user = db.query(User).filter(User.id == user_id).first()
            if user is not None:
                send_email(
                    user.email,
                    "JobHunter AI: Takip zamani gelen basvurularin var",
                    "Takip tarihi yakinlasan basvurularin:\n\n" + "\n".join(lines),
                )

    return created
