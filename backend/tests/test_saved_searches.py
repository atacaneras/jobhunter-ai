from datetime import datetime, timedelta, timezone

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.models.application import Application
from app.models.job import Job
from app.models.profile import UserProfile
from app.models.user import User
from app.services.notifications import (
    create_follow_up_reminders,
    notify_saved_searches,
)


def _create_job(db_session: Session, suffix: str, **overrides) -> Job:
    now = datetime.now(timezone.utc)
    data = {
        "source": "fake-source",
        "source_job_id": f"job-{suffix}",
        "title": f"Python Developer {suffix}",
        "company": "Example Co",
        "description": "Build Python APIs with Django.",
        "location": "Remote, Europe",
        "work_mode": "remote",
        "application_url": f"https://example.com/jobs/{suffix}",
        "skills": ["Python", "Django"],
        "is_active": True,
        "created_at": now,
    }
    data.update(overrides)
    job = Job(**data)
    db_session.add(job)
    db_session.commit()
    db_session.refresh(job)
    return job


def test_saved_search_crud(
    client: TestClient, auth_headers: dict, user: User
) -> None:
    created = client.post(
        "/api/saved-searches",
        json={
            "name": "Python Remote",
            "criteria": {"q": "python", "work_mode": "remote"},
        },
        headers=auth_headers,
    )
    assert created.status_code == 201, created.text
    search_id = created.json()["id"]

    listed = client.get("/api/saved-searches", headers=auth_headers)
    assert listed.status_code == 200
    assert [item["name"] for item in listed.json()] == ["Python Remote"]

    deleted = client.delete(f"/api/saved-searches/{search_id}", headers=auth_headers)
    assert deleted.status_code == 200, deleted.text

    again = client.delete(f"/api/saved-searches/{search_id}", headers=auth_headers)
    assert again.status_code == 404


def test_notify_saved_searches_matches_new_jobs(
    client: TestClient, auth_headers: dict, db_session: Session, user: User
) -> None:
    created = client.post(
        "/api/saved-searches",
        json={"name": "Python", "criteria": {"q": "python", "work_mode": "remote"}},
        headers=auth_headers,
    )
    assert created.status_code == 201, created.text

    _create_job(db_session, "match-1")
    _create_job(db_session, "nomatch-1", title="Nurse", description="Care work.")

    assert notify_saved_searches(db_session) == 1

    notifications = client.get("/api/notifications", headers=auth_headers)
    assert notifications.status_code == 200, notifications.text
    items = notifications.json()
    assert len(items) == 1
    assert items[0]["kind"] == "saved_search"
    assert "Python Developer match-1" in items[0]["title"]

    count = client.get("/api/notifications/unread-count", headers=auth_headers)
    assert count.json()["count"] == 1

    # Ikinci cagri: son kontrolden sonra yeni ilan yok, bildirim uretilmez.
    assert notify_saved_searches(db_session) == 0

    read = client.post(
        f"/api/notifications/{items[0]['id']}/read", headers=auth_headers
    )
    assert read.status_code == 200, read.text
    assert read.json()["is_read"] is True

    count = client.get("/api/notifications/unread-count", headers=auth_headers)
    assert count.json()["count"] == 0


def test_follow_up_reminders_dedupe_and_closed(
    client: TestClient, db_session: Session, user: User
) -> None:
    job = _create_job(db_session, "follow-1")
    now = datetime.now(timezone.utc)
    application = Application(
        user_id=user.id,
        job_id=job.id,
        job_title=job.title,
        company=job.company,
        application_url=job.application_url,
        source=job.source,
        status="applied",
        follow_up_at=now + timedelta(hours=2),
    )
    closed_job = _create_job(db_session, "follow-2")
    closed = Application(
        user_id=user.id,
        job_id=closed_job.id,
        job_title=closed_job.title,
        company=closed_job.company,
        application_url=closed_job.application_url,
        source=closed_job.source,
        status="rejected",
        follow_up_at=now + timedelta(hours=1),
    )
    db_session.add_all([application, closed])
    db_session.commit()

    assert create_follow_up_reminders(db_session) == 1
    # Ayni gun ikinci cagri yeni bildirim uretmez (20 saat dedupe penceresi).
    assert create_follow_up_reminders(db_session) == 0


def test_cover_letter_uses_profile_and_job(
    client: TestClient, auth_headers: dict, db_session: Session, user: User
) -> None:
    profile = UserProfile(
        user_id=user.id,
        full_name="Jane Doe",
        headline="Backend Developer",
        skills=["Python", "Django"],
    )
    db_session.add(profile)
    job = _create_job(db_session, "letter-1")
    db_session.commit()

    response = client.post(
        f"/api/jobs/{job.id}/cover-letter", headers=auth_headers
    )
    assert response.status_code == 200, response.text
    text = response.json()["cover_letter"]
    assert "Example Co" in text
    assert "Jane Doe" in text
    assert "Python" in text
