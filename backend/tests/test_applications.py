from app.models.job import Job


def create_job(db_session) -> Job:
    job = Job(
        source="arbeitnow",
        source_job_id="job-1",
        title="Backend Developer",
        company="Example Co",
        application_url="https://example.com/jobs/job-1",
        skills=["Python"],
        is_active=True,
    )
    db_session.add(job)
    db_session.commit()
    db_session.refresh(job)

    return job


def test_create_and_list_application(client, db_session, auth_headers):
    job = create_job(db_session)

    response = client.post(
        "/api/applications",
        json={"job_id": str(job.id), "status": "applied"},
        headers=auth_headers,
    )

    assert response.status_code == 201

    application = response.json()
    assert application["job_title"] == "Backend Developer"
    assert application["company"] == "Example Co"
    assert application["status"] == "applied"
    assert application["applied_at"] is not None
    assert len(application["events"]) == 1

    list_response = client.get("/api/applications", headers=auth_headers)

    assert list_response.status_code == 200
    assert len(list_response.json()) == 1

    duplicate = client.post(
        "/api/applications",
        json={"job_id": str(job.id)},
        headers=auth_headers,
    )

    assert duplicate.status_code == 201
    assert duplicate.json()["id"] == application["id"]


def test_update_status_creates_event(client, db_session, auth_headers):
    job = create_job(db_session)

    created = client.post(
        "/api/applications",
        json={"job_id": str(job.id)},
        headers=auth_headers,
    ).json()

    response = client.patch(
        f"/api/applications/{created['id']}",
        json={
            "status": "applied",
            "notes": "Recruiter ile görüşüldü.",
        },
        headers=auth_headers,
    )

    assert response.status_code == 200

    application = response.json()
    assert application["status"] == "applied"
    assert application["notes"] == "Recruiter ile görüşüldü."
    assert [event["status"] for event in application["events"]] == [
        "saved",
        "applied",
    ]


def test_invalid_status_rejected(client, db_session, auth_headers):
    job = create_job(db_session)

    response = client.post(
        "/api/applications",
        json={"job_id": str(job.id), "status": "unknown-status"},
        headers=auth_headers,
    )

    assert response.status_code == 422


def test_application_is_private_to_owner(
    client,
    db_session,
    auth_headers,
    admin_headers,
):
    job = create_job(db_session)

    created = client.post(
        "/api/applications",
        json={"job_id": str(job.id)},
        headers=auth_headers,
    ).json()

    other_list = client.get("/api/applications", headers=admin_headers)
    assert other_list.json() == []

    forbidden_update = client.patch(
        f"/api/applications/{created['id']}",
        json={"status": "interview"},
        headers=admin_headers,
    )
    assert forbidden_update.status_code == 404

    forbidden_delete = client.delete(
        f"/api/applications/{created['id']}",
        headers=admin_headers,
    )
    assert forbidden_delete.status_code == 404


def test_delete_application(client, db_session, auth_headers):
    job = create_job(db_session)

    created = client.post(
        "/api/applications",
        json={"job_id": str(job.id)},
        headers=auth_headers,
    ).json()

    response = client.delete(
        f"/api/applications/{created['id']}",
        headers=auth_headers,
    )

    assert response.status_code == 204
    assert client.get("/api/applications", headers=auth_headers).json() == []
