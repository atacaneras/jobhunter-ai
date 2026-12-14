from datetime import datetime, timedelta, timezone

from app.models.job import Job
from app.models.source_sync import SourceSyncState
from app.models.source_sync_event import SourceSyncEvent


def build_job(source: str, title: str, is_active: bool = True) -> Job:
    return Job(
        source=source,
        source_job_id=f"{source}-{title}",
        title=title,
        company="Example Co",
        application_url=f"https://example.com/{source}/{title}",
        skills=[],
        is_active=is_active,
    )


def test_source_status_summary(client, db_session, admin_headers):
    now = datetime.now(timezone.utc)

    db_session.add(
        SourceSyncState(
            source="arbeitnow",
            last_attempt_at=now,
            last_successful_full_sync_at=now - timedelta(days=1),
            last_status="failed",
            last_error="network down",
            last_jobs_count=42,
        )
    )

    db_session.add_all([
        build_job("arbeitnow", "active-one"),
        build_job("arbeitnow", "active-two"),
        build_job("arbeitnow", "inactive-one", is_active=False),
        build_job("other-source", "other-job"),
    ])

    db_session.add_all([
        SourceSyncEvent(
            source="arbeitnow",
            status="success",
            jobs_count=40,
            started_at=now - timedelta(hours=3),
            finished_at=now - timedelta(hours=3) + timedelta(seconds=5),
            duration_ms=5000,
        ),
        SourceSyncEvent(
            source="arbeitnow",
            status="failed",
            error="timeout",
            started_at=now - timedelta(hours=2),
            finished_at=now - timedelta(hours=2) + timedelta(seconds=2),
            duration_ms=2000,
        ),
        SourceSyncEvent(
            source="arbeitnow",
            status="failed",
            error="network down",
            started_at=now - timedelta(hours=1),
            finished_at=now - timedelta(hours=1) + timedelta(seconds=1),
            duration_ms=1000,
        ),
    ])

    db_session.commit()

    response = client.get("/api/admin/sources", headers=admin_headers)

    assert response.status_code == 200

    items = {item["source"]: item for item in response.json()["items"]}

    assert {"arbeitnow", "other-source"} <= set(items)

    arbeitnow = items["arbeitnow"]
    assert arbeitnow["last_status"] == "failed"
    assert arbeitnow["last_error"] == "network down"
    assert arbeitnow["last_jobs_count"] == 42
    assert arbeitnow["active_jobs"] == 2
    assert arbeitnow["total_jobs"] == 3
    assert arbeitnow["consecutive_failures"] == 2
    assert [event["status"] for event in arbeitnow["events"]] == [
        "failed",
        "failed",
        "success",
    ]

    other = items["other-source"]
    assert other["last_status"] is None
    assert other["active_jobs"] == 1
    assert other["total_jobs"] == 1
    assert other["events"] == []


def test_source_events_endpoint_respects_limit(
    client,
    db_session,
    admin_headers,
):
    now = datetime.now(timezone.utc)

    for index in range(5):
        db_session.add(
            SourceSyncEvent(
                source="arbeitnow",
                status="success",
                jobs_count=index,
                started_at=now - timedelta(minutes=index),
            )
        )

    db_session.commit()

    response = client.get(
        "/api/admin/sources/arbeitnow/events?limit=3",
        headers=admin_headers,
    )

    assert response.status_code == 200
    events = response.json()
    assert len(events) == 3
    assert events[0]["jobs_count"] == 0


def test_admin_can_trigger_single_source_sync(client, admin_headers, monkeypatch):
    calls = {}

    class DummyTask:
        id = "task-source-1"

    def fake_delay(*, full_sync=False, source_name=None):
        calls["full_sync"] = full_sync
        calls["source_name"] = source_name
        return DummyTask()

    monkeypatch.setattr(
        "app.api.routes.admin.collect_jobs_task.delay",
        fake_delay,
    )

    response = client.post(
        "/api/admin/sources/arbeitnow/sync",
        headers=admin_headers,
    )

    assert response.status_code == 200
    assert calls == {"full_sync": False, "source_name": "arbeitnow"}
    assert response.json()["source"] == "arbeitnow"


def test_admin_daily_job_counts(client, db_session, admin_headers):
    now = datetime.now(timezone.utc)
    today_job_1 = build_job("arbeitnow", "Today 1")
    today_job_1.created_at = now
    today_job_2 = build_job("arbeitnow", "Today 2")
    today_job_2.created_at = now
    three_days_ago = build_job("arbeitnow", "Three Days Ago")
    three_days_ago.created_at = now - timedelta(days=3)
    old_job = build_job("arbeitnow", "Old")
    old_job.created_at = now - timedelta(days=10)
    db_session.add_all([today_job_1, today_job_2, three_days_ago, old_job])
    db_session.commit()

    response = client.get("/api/admin/jobs/daily", headers=admin_headers)

    assert response.status_code == 200
    items = response.json()
    assert len(items) == 7
    assert sum(item["count"] for item in items) == 3
    assert items[-1]["count"] == 2
    assert items[-4]["count"] == 1


def test_admin_purge_passive_jobs(client, db_session, admin_headers):
    now = datetime.now(timezone.utc)
    old_passive = build_job("arbeitnow", "Old Passive", is_active=False)
    old_passive.last_seen_at = now - timedelta(days=40)
    recent_passive = build_job("arbeitnow", "Recent Passive", is_active=False)
    recent_passive.last_seen_at = now - timedelta(days=5)
    old_active = build_job("arbeitnow", "Old Active", is_active=True)
    old_active.last_seen_at = now - timedelta(days=40)
    db_session.add_all([old_passive, recent_passive, old_active])
    db_session.commit()

    response = client.post("/api/admin/jobs/purge-passive", headers=admin_headers)

    assert response.status_code == 200
    assert response.json()["deleted"] == 1
    assert db_session.query(Job).count() == 2
