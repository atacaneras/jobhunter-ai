import asyncio
from datetime import datetime, timedelta, timezone

from app.models.job import Job
from app.models.source_sync import SourceSyncState
from app.models.source_sync_event import SourceSyncEvent
from app.schemas.job import JobCreate
from app.services.job_sources.base import JobSearchResult, JobSource
import app.services.job_collector as collector


class FakeSource(JobSource):
    name = "fake-source"

    def __init__(self, jobs: list[JobCreate], complete: bool = True):
        self.jobs = jobs
        self.complete = complete
        self.error: Exception | None = None
        self.calls = 0

    async def search(self, query="", location=None, page=1, max_pages=None):
        self.calls += 1

        if self.error is not None:
            raise self.error

        return JobSearchResult(jobs=self.jobs, complete=self.complete)


def build_job_data(source_job_id: str = "job-1") -> JobCreate:
    return JobCreate(
        source="fake-source",
        source_job_id=source_job_id,
        title="Backend Developer",
        company="Example Co",
        application_url=f"https://example.com/jobs/{source_job_id}",
        skills=["Python"],
    )


def test_collect_creates_and_updates_jobs(db_session, monkeypatch):
    fake_source = FakeSource([build_job_data()])
    monkeypatch.setattr(collector, "get_sources", lambda: [fake_source])

    result = asyncio.run(collector.collect_jobs(db_session))

    assert result["created"] == 1
    assert result["updated"] == 0
    assert result["failed_sources"] == []

    assert db_session.query(Job).count() == 1

    state = db_session.get(SourceSyncState, "fake-source")
    assert state.last_status == "success"
    assert state.last_jobs_count == 1
    assert state.last_error is None

    event = (
        db_session.query(SourceSyncEvent)
        .filter(SourceSyncEvent.source == "fake-source")
        .one()
    )
    assert event.status == "success"
    assert event.jobs_count == 1
    assert event.finished_at is not None
    assert event.duration_ms is not None

    second_result = asyncio.run(collector.collect_jobs(db_session))

    assert second_result["created"] == 0
    assert second_result["updated"] == 1
    assert db_session.query(Job).count() == 1
    assert db_session.query(SourceSyncEvent).count() == 2


def test_collect_records_failure(db_session, monkeypatch):
    fake_source = FakeSource([])
    fake_source.error = RuntimeError("network down")

    monkeypatch.setattr(collector, "get_sources", lambda: [fake_source])

    result = asyncio.run(collector.collect_jobs(db_session))

    assert result["failed_sources"] == [
        {"source": "fake-source", "error": "network down"}
    ]

    state = db_session.get(SourceSyncState, "fake-source")
    assert state.last_status == "failed"
    assert state.last_error == "network down"

    event = (
        db_session.query(SourceSyncEvent)
        .filter(SourceSyncEvent.source == "fake-source")
        .one()
    )
    assert event.status == "failed"
    assert event.error == "network down"
    assert event.finished_at is not None


def test_full_sync_with_empty_result_preserves_existing_jobs(
    db_session,
    monkeypatch,
):
    existing = Job(
        source="fake-source",
        source_job_id="existing-1",
        title="Existing Job",
        company="Example Co",
        application_url="https://example.com/jobs/existing-1",
        skills=[],
        is_active=True,
        last_seen_at=datetime.now(timezone.utc),
    )
    db_session.add(existing)
    db_session.commit()

    fake_source = FakeSource([])
    monkeypatch.setattr(collector, "get_sources", lambda: [fake_source])

    result = asyncio.run(collector.collect_jobs(db_session, full_sync=True))

    assert result["failed_sources"][0]["source"] == "fake-source"

    db_session.refresh(existing)
    assert existing.is_active is True

    state = db_session.get(SourceSyncState, "fake-source")
    assert state.last_status == "failed"

    event = (
        db_session.query(SourceSyncEvent)
        .filter(SourceSyncEvent.source == "fake-source")
        .one()
    )
    assert event.status == "failed"
    assert "zero jobs" in event.error


def test_full_sync_skips_missing_logic_for_snapshot_sources(
    db_session,
    monkeypatch,
):
    existing = Job(
        source="fake-source",
        source_job_id="old-job",
        title="Old Job",
        company="Example Co",
        application_url="https://example.com/jobs/old-job",
        skills=[],
        is_active=True,
    )
    db_session.add(existing)
    db_session.commit()

    fake_source = FakeSource([build_job_data("new-job")])
    fake_source.supports_full_sync = False
    monkeypatch.setattr(collector, "get_sources", lambda: [fake_source])

    result = asyncio.run(collector.collect_jobs(db_session, full_sync=True))

    assert result["created"] == 1
    assert result["missing"] == 0
    assert fake_source.calls == 1

    db_session.refresh(existing)
    assert existing.is_active is True

    state = db_session.get(SourceSyncState, "fake-source")
    assert state.last_status == "success"
    assert state.last_successful_full_sync_at is None


def test_collect_jobs_filters_by_source_name(db_session, monkeypatch):
    calls = []

    class NamedSource(FakeSource):
        def __init__(self, name):
            super().__init__([build_job_data(name + "-1")])
            self.name = name

        async def search(self, query="", location=None, page=1, max_pages=None):
            calls.append(self.name)
            return await super().search(query, location, page, max_pages)

    monkeypatch.setattr(
        collector,
        "get_sources",
        lambda: [NamedSource("a"), NamedSource("b")],
    )

    result = asyncio.run(
        collector.collect_jobs(db_session, source_name="a")
    )

    assert calls == ["a"]
    assert result["created"] == 1


def test_full_sync_uses_snapshot_page_depth(db_session, monkeypatch):
    seen_pages = []

    class DepthSource(FakeSource):
        supports_full_sync = False
        full_sync_pages = 3

        async def search(self, query="", location=None, page=1, max_pages=None):
            seen_pages.append(max_pages)
            return await super().search(query, location, page, max_pages)

    source = DepthSource([build_job_data("deep-1")])
    monkeypatch.setattr(collector, "get_sources", lambda: [source])

    asyncio.run(collector.collect_jobs(db_session, full_sync=True))
    asyncio.run(collector.collect_jobs(db_session, full_sync=False))

    assert seen_pages == [3, 1]


def test_full_sync_deactivates_stale_snapshot_jobs(db_session, monkeypatch):
    now = datetime.now(timezone.utc)
    stale = Job(
        source="fake-source",
        source_job_id="stale-1",
        title="Stale Job",
        company="Example Co",
        application_url="https://example.com/jobs/stale-1",
        skills=[],
        is_active=True,
        last_seen_at=now - timedelta(days=31),
    )
    recent = Job(
        source="fake-source",
        source_job_id="recent-1",
        title="Recent Job",
        company="Example Co",
        application_url="https://example.com/jobs/recent-1",
        skills=[],
        is_active=True,
        last_seen_at=now - timedelta(days=5),
    )
    db_session.add_all([stale, recent])
    db_session.commit()

    fake_source = FakeSource([build_job_data("new-1")])
    fake_source.supports_full_sync = False
    monkeypatch.setattr(collector, "get_sources", lambda: [fake_source])

    asyncio.run(collector.collect_jobs(db_session, full_sync=True))

    db_session.refresh(stale)
    db_session.refresh(recent)
    assert stale.is_active is False
    assert recent.is_active is True


def test_cross_source_duplicate_detection(db_session):
    existing = Job(
        source="remoteok",
        source_job_id="x1",
        title="Backend Developer",
        company="Example Co",
        location="Worldwide",
        work_mode="remote",
        application_url="https://example.com/a",
        is_active=True,
    )
    db_session.add(existing)
    db_session.commit()

    same_remote = {
        "source": "remotive",
        "company": "Example Co.",
        "title": "backend developer",
        "work_mode": "remote",
        "location": "Remote, EU",
    }
    assert collector.find_cross_source_duplicate([existing], same_remote) is existing

    # Ayni unvan ama ofis isi ve farkli konum: mukerrer sayilmaz.
    different_city = {
        "source": "greenhouse",
        "company": "Example Co",
        "title": "Backend Developer",
        "work_mode": "onsite",
        "location": "Berlin, Germany",
    }
    assert collector.find_cross_source_duplicate([existing], different_city) is None

    # Ayni kaynak mukerrer sayilmaz.
    same_source = dict(same_remote, source="remoteok")
    assert collector.find_cross_source_duplicate([existing], same_source) is None
