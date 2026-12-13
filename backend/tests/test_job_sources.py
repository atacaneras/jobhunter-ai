import asyncio

import httpx

from app.services.job_sources.himalayas import HimalayasSource
from app.services.job_sources.remoteok import RemoteOKSource


def build_client(handler) -> httpx.AsyncClient:
    return httpx.AsyncClient(transport=httpx.MockTransport(handler))


def test_remoteok_parses_jobs_and_applies_filters():
    payload = [
        {"legal": "API terms"},
        {
            "id": "1",
            "slug": "python-dev-1",
            "position": "Python Developer",
            "company": "Acme",
            "location": "Worldwide",
            "tags": ["python", "backend"],
            "description": "<p>Build <b>APIs</b></p>",
            "url": "https://remoteok.com/jobs/1",
            "apply_url": "https://acme.example/apply",
            "date": "2026-12-01T10:00:00+00:00",
            "salary_min": 50000,
            "salary_max": 70000,
        },
        {
            "id": "2",
            "position": "Designer",
            "company": "Other",
            "tags": ["design"],
            "url": "https://remoteok.com/jobs/2",
        },
    ]

    source = RemoteOKSource(
        client=build_client(lambda request: httpx.Response(200, json=payload))
    )

    result = asyncio.run(source.search(query="python", max_pages=1))

    assert len(result.jobs) == 1
    job = result.jobs[0]
    assert job.title == "Python Developer"
    assert job.company == "Acme"
    assert str(job.application_url) == "https://remoteok.com/jobs/1"
    assert job.description == "Build APIs"
    assert job.skills == ["python", "backend"]
    assert job.work_mode == "remote"
    assert job.salary_min == 50000
    assert job.published_at is not None

    no_match = asyncio.run(
        RemoteOKSource(
            client=build_client(
                lambda request: httpx.Response(200, json=payload)
            )
        ).search(query="nurse", max_pages=1)
    )

    assert no_match.jobs == []


def test_himalayas_paginates_and_parses_jobs():
    job = {
        "guid": "abc-123",
        "title": "Backend Engineer",
        "companyName": "Example Inc",
        "locationRestrictions": ["Europe", "Worldwide"],
        "categories": ["Python", "APIs"],
        "description": "<p>Remote backend role</p>",
        "employmentType": "Full Time",
        "applicationLink": "https://himalayas.app/jobs/abc-123",
        "pubDate": "2026-12-10T09:00:00.000Z",
        "minSalary": 60000,
        "maxSalary": 90000,
        "currency": "USD",
        "salaryPeriod": "yearly",
    }

    def handler(request: httpx.Request) -> httpx.Response:
        offset = int(request.url.params.get("offset", "0"))

        return httpx.Response(
            200,
            json={
                "jobs": [job] if offset == 0 else [],
                "totalCount": 1,
                "offset": offset,
                "limit": 20,
            },
        )

    source = HimalayasSource(client=build_client(handler))
    result = asyncio.run(source.search(query="backend", max_pages=1))

    assert result.complete is True
    assert len(result.jobs) == 1

    parsed = result.jobs[0]
    assert parsed.source == "himalayas"
    assert parsed.source_job_id == "abc-123"
    assert parsed.location == "Europe, Worldwide"
    assert parsed.skills == ["Python", "APIs"]
    assert parsed.employment_type == "Full Time"
    assert parsed.salary_min == 60000
    assert parsed.published_at is not None


def test_himalayas_location_filter():
    job = {
        "guid": "abc-124",
        "title": "Backend Engineer",
        "companyName": "Example Inc",
        "locationRestrictions": ["United States"],
        "categories": [],
        "description": "Role",
        "applicationLink": "https://himalayas.app/jobs/abc-124",
    }

    source = HimalayasSource(
        client=build_client(
            lambda request: httpx.Response(
                200,
                json={"jobs": [job], "totalCount": 1},
            )
        )
    )

    result = asyncio.run(source.search(query="", location="Europe", max_pages=1))

    assert result.jobs == []


def test_himalayas_skips_non_yearly_salary():
    job = {
        "guid": "abc-125",
        "title": "Backend Engineer",
        "companyName": "Example Inc",
        "description": "Role",
        "applicationLink": "https://himalayas.app/jobs/abc-125",
        "minSalary": 26.63,
        "maxSalary": 28.89,
        "salaryPeriod": "hourly",
    }

    source = HimalayasSource(
        client=build_client(
            lambda request: httpx.Response(
                200,
                json={"jobs": [job], "totalCount": 1},
            )
        )
    )

    result = asyncio.run(source.search(query="", max_pages=1))

    assert result.jobs[0].salary_min is None
    assert result.jobs[0].salary_max is None
