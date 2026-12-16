from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.models.job import Job


def _create_job(db_session: Session, suffix: str) -> Job:
    job = Job(
        source="fake-source",
        source_job_id=f"job-{suffix}",
        title=f"Backend Developer {suffix}",
        company="Example Co",
        application_url=f"https://example.com/jobs/{suffix}",
        is_active=True,
    )
    db_session.add(job)
    db_session.commit()
    db_session.refresh(job)
    return job


def test_report_lifecycle_and_admin_deactivate(
    client: TestClient,
    auth_headers: dict,
    admin_headers: dict,
    db_session: Session,
) -> None:
    job = _create_job(db_session, "report-1")

    created = client.post(
        f"/api/jobs/{job.id}/report",
        json={"reason": "broken_link", "detail": "Link 404 veriyor"},
        headers=auth_headers,
    )
    assert created.status_code == 201, created.text
    report = created.json()
    assert report["status"] == "open"
    assert report["reason"] == "broken_link"

    listed = client.get("/api/admin/reports", headers=admin_headers)
    assert listed.status_code == 200, listed.text
    assert len(listed.json()) == 1
    assert listed.json()[0]["job_title"] == job.title

    dismissed = client.post(
        f"/api/admin/reports/{report['id']}/resolve",
        json={"action": "dismiss"},
        headers=admin_headers,
    )
    assert dismissed.status_code == 200, dismissed.text
    assert dismissed.json()["status"] == "dismissed"

    # Ikinci bildirim: isi pasife al
    second = client.post(
        f"/api/jobs/{job.id}/report",
        json={"reason": "spam"},
        headers=auth_headers,
    )
    assert second.status_code == 201, second.text

    actioned = client.post(
        f"/api/admin/reports/{second.json()['id']}/resolve",
        json={"action": "deactivate"},
        headers=admin_headers,
    )
    assert actioned.status_code == 200, actioned.text
    assert actioned.json()["status"] == "actioned"

    jobs = client.get("/api/jobs", headers=auth_headers)
    assert jobs.status_code == 200
    titles = [item["title"] for item in jobs.json()["items"]]
    assert job.title not in titles


def test_hide_job_excludes_from_list(
    client: TestClient, auth_headers: dict, db_session: Session
) -> None:
    hidden = _create_job(db_session, "hide-1")
    visible = _create_job(db_session, "hide-2")

    first = client.post(f"/api/jobs/{hidden.id}/hide", headers=auth_headers)
    assert first.status_code == 200, first.text
    assert first.json()["hidden"] is True

    # Idempotent: ikinci gizleme de 200 doner.
    second = client.post(f"/api/jobs/{hidden.id}/hide", headers=auth_headers)
    assert second.status_code == 200, second.text

    jobs = client.get("/api/jobs", headers=auth_headers)
    titles = [item["title"] for item in jobs.json()["items"]]
    assert hidden.title not in titles
    assert visible.title in titles


def test_report_on_missing_job_returns_404(
    client: TestClient, auth_headers: dict
) -> None:
    import uuid

    response = client.post(
        f"/api/jobs/{uuid.uuid4()}/report",
        json={"reason": "other"},
        headers=auth_headers,
    )
    assert response.status_code == 404
