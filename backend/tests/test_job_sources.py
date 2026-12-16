import asyncio

import httpx

from app.services.job_sources.ashby import AshbySource
from app.services.job_sources.himalayas import HimalayasSource
from app.services.job_sources.jobicy import JobicySource
from app.services.job_sources.remoteok import RemoteOKSource
from app.services.job_sources.remotive import RemotiveSource
from app.services.job_sources.weworkremotely import WeWorkRemotelySource
from app.services.job_sources.workingnomads import WorkingNomadsSource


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


def test_jobicy_parses_and_paginates():
    def handler(request: httpx.Request) -> httpx.Response:
        cursor = request.url.params.get("cursor")
        if cursor:
            return httpx.Response(
                200,
                json={
                    "hasMore": False,
                    "nextCursor": None,
                    "jobs": [
                        {
                            "id": 2,
                            "jobTitle": "Backend Engineer",
                            "companyName": "Beta",
                            "jobGeo": "Worldwide",
                            "jobIndustry": ["Backend"],
                            "jobType": ["Full-Time"],
                            "jobLevel": "Senior",
                            "jobDescription": "<p>APIs and more</p>",
                            "pubDate": "2026-12-10T09:00:00+00:00",
                            "url": "https://jobicy.com/jobs/2",
                        }
                    ],
                },
            )
        return httpx.Response(
            200,
            json={
                "hasMore": True,
                "nextCursor": "abc123",
                "jobs": [
                    {
                        "id": 1,
                        "jobTitle": "Backend Developer",
                        "companyName": "Acme",
                        "jobGeo": "Europe",
                        "jobIndustry": ["DevOps"],
                        "jobType": ["Full-Time"],
                        "jobLevel": "Mid-Level",
                        "jobDescription": "<p>Build <b>APIs</b></p>",
                        "pubDate": "2026-12-10T09:00:00+00:00",
                        "url": "https://jobicy.com/jobs/1",
                    }
                ],
            },
        )

    source = JobicySource(client=build_client(handler))
    result = asyncio.run(source.search(query="backend"))

    assert result.complete is True
    assert [job.title for job in result.jobs] == [
        "Backend Developer",
        "Backend Engineer",
    ]
    first = result.jobs[0]
    assert first.source == "jobicy"
    assert first.source_job_id == "1"
    assert first.company == "Acme"
    assert first.location == "Europe"
    assert first.skills == ["DevOps"]
    assert first.employment_type == "Full-Time"
    assert first.experience_level == "Mid-Level"
    assert first.description == "Build APIs"
    assert first.published_at is not None


def test_weworkremotely_parses_rss():
    rss = """<?xml version="1.0" encoding="UTF-8"?>
<rss version="2.0"><channel>
<item>
<title>Acme: Senior Python Developer</title>
<region>Anywhere in the World</region>
<category>Programming</category>
<description>&lt;p&gt;Build &lt;b&gt;APIs&lt;/b&gt;&lt;/p&gt;</description>
<pubDate>Thu, 10 Dec 2026 09:00:00 +0000</pubDate>
<guid>https://weworkremotely.com/remote-jobs/acme-senior-python-1</guid>
<link>https://weworkremotely.com/remote-jobs/acme-senior-python-1?utm_source=rss</link>
</item>
<item>
<title>Other: Nurse</title>
<region>USA Only</region>
<category>Health</category>
<description>&lt;p&gt;Care role&lt;/p&gt;</description>
<pubDate>Thu, 10 Dec 2026 10:00:00 +0000</pubDate>
<guid>https://weworkremotely.com/remote-jobs/other-nurse-2</guid>
<link>https://weworkremotely.com/remote-jobs/other-nurse-2</link>
</item>
</channel></rss>"""

    source = WeWorkRemotelySource(
        client=build_client(lambda request: httpx.Response(200, text=rss))
    )
    result = asyncio.run(source.search(query="python", max_pages=1))

    assert result.complete is True
    assert len(result.jobs) == 1
    job = result.jobs[0]
    assert job.source == "weworkremotely"
    assert job.title == "Senior Python Developer"
    assert job.company == "Acme"
    assert job.location == "Anywhere in the World"
    assert job.skills == ["Programming"]
    assert job.description == "Build APIs"
    assert str(job.application_url) == (
        "https://weworkremotely.com/remote-jobs/acme-senior-python-1"
    )
    assert job.published_at is not None


def test_himalayas_truncates_long_location_list():
    job = {
        "guid": "abc-200",
        "title": "Backend Engineer",
        "companyName": "Example Inc",
        "locationRestrictions": [f"Country {i}" for i in range(60)],
        "categories": [],
        "description": "Role",
        "applicationLink": "https://himalayas.app/jobs/abc-200",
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

    assert len(result.jobs) == 1
    assert len(result.jobs[0].location) <= 250


def test_remotive_parses_jobs_and_filters():
    payload = {
        "jobs": [
            {
                "id": 123,
                "url": "https://remotive.com/remote-jobs/software-dev/python-dev-123",
                "title": "Python Developer",
                "company_name": "Acme",
                "candidate_required_location": "Worldwide",
                "tags": ["python", "django"],
                "job_type": "full_time",
                "salary": "$70,000 - $90,000",
                "description": "<p>Build <b>APIs</b></p>",
                "publication_date": "2026-12-01T10:00:00",
            },
            {
                "id": 124,
                "url": "https://remotive.com/remote-jobs/design/designer-124",
                "title": "Product Designer",
                "company_name": "Other",
                "candidate_required_location": "USA only",
                "tags": ["figma"],
                "description": "<p>Design things</p>",
                "publication_date": "2026-12-02T10:00:00",
            },
        ]
    }

    source = RemotiveSource(
        client=build_client(lambda request: httpx.Response(200, json=payload))
    )

    result = asyncio.run(source.search(query="python", max_pages=1))

    assert len(result.jobs) == 1
    job = result.jobs[0]
    assert job.source == "remotive"
    assert job.title == "Python Developer"
    assert job.company == "Acme"
    assert job.description == "Build APIs"
    assert job.skills == ["python", "django"]
    assert job.salary_min == 70000
    assert job.salary_max == 90000
    assert job.salary_currency == "USD"
    assert job.employment_type == "full time"
    assert job.published_at is not None


def test_workingnomads_parses_jobs_and_filters():
    payload = [
        {
            "url": "https://www.workingnomads.com/job/go/2087212/",
            "title": "Senior Vue Developer",
            "company_name": "Acme",
            "location": "Worldwide",
            "category_name": "Development",
            "tags": "vue, nuxt, javascript",
            "description": "<p>Build <b>apps</b></p>",
            "pub_date": "2026-12-01 10:00:00",
        },
        {
            "url": "https://www.workingnomads.com/job/go/2087213/",
            "title": "Nurse",
            "company_name": "Other",
            "location": "USA",
            "category_name": "Health",
            "tags": ["care"],
            "description": "<p>Care</p>",
            "pub_date": "2026-12-02 10:00:00",
        },
    ]

    source = WorkingNomadsSource(
        client=build_client(lambda request: httpx.Response(200, json=payload))
    )

    result = asyncio.run(source.search(query="vue", max_pages=1))

    assert len(result.jobs) == 1
    job = result.jobs[0]
    assert job.source == "workingnomads"
    assert job.source_job_id == "2087212"
    assert job.title == "Senior Vue Developer"
    assert job.description == "Build apps"
    assert "vue" in job.skills
    assert "Development" in job.skills


def test_ashby_parses_boards_and_classifies_work_place():
    def handler(request):
        if "/job-board/linear" in str(request.url):
            return httpx.Response(200, json={
                "jobs": [
                    {
                        "id": "job-1",
                        "title": "Software Engineer",
                        "department": "Engineering",
                        "employmentType": "FullTime",
                        "location": "Europe",
                        "secondaryLocations": [{"name": "Germany"}],
                        "publishedAt": "2026-12-01T10:00:00.000Z",
                        "isListed": True,
                        "isRemote": True,
                        "workplaceType": "Remote",
                        "applyUrl": "https://jobs.ashbyhq.com/linear/job-1/application",
                        "jobUrl": "https://jobs.ashbyhq.com/linear/job-1",
                        "descriptionHtml": "<p>Build <b>product</b></p>",
                    },
                    {
                        "id": "job-2",
                        "title": "Designer",
                        "department": "Design",
                        "employmentType": "FullTime",
                        "location": "San Francisco, CA",
                        "publishedAt": "2026-12-02T10:00:00.000Z",
                        "isListed": True,
                        "isRemote": False,
                        "workplaceType": "On-site",
                        "applyUrl": "https://jobs.ashbyhq.com/linear/job-2/application",
                        "descriptionHtml": "<p>Design</p>",
                    },
                    {
                        "id": "job-3",
                        "title": "Hidden Role",
                        "isListed": False,
                        "applyUrl": "https://jobs.ashbyhq.com/linear/job-3/application",
                    },
                ]
            })
        return httpx.Response(404, json={})

    source = AshbySource(
        client=build_client(handler),
        boards=["linear", "closedboard"],
    )

    result = asyncio.run(source.search(query="", max_pages=1))

    assert len(result.jobs) == 2
    by_title = {job.title: job for job in result.jobs}
    remote = by_title["Software Engineer"]
    assert remote.source == "ashby"
    assert remote.company == "Linear"
    assert remote.work_mode == "remote"
    assert remote.employment_type == "Full-time"
    assert remote.location == "Europe, Germany"
    assert remote.description == "Build product"
    assert remote.skills == ["Engineering"]
    assert by_title["Designer"].work_mode == "onsite"
    assert by_title["Designer"].location == "San Francisco, CA"
