from datetime import datetime, timezone

from app.api.routes import jobs as jobs_route
from app.models.application import Application
from app.models.job import Job
from app.models.profile import UserProfile


def _job(source_job_id, title, description, published_at):
    return Job(
        source="test",
        source_job_id=source_job_id,
        title=title,
        company="Example Co",
        description=description,
        application_url=f"https://example.com/jobs/{source_job_id}",
        skills=["C#", ".NET"] if "Backend" in title else [],
        is_active=True,
        published_at=published_at,
    )


def test_old_high_match_job_survives_candidate_limit(
    client, db_session, user, auth_headers, monkeypatch
):
    monkeypatch.setattr(jobs_route, "MAX_MATCH_CANDIDATES", 1)
    jobs_route._MATCH_CACHE.clear()

    db_session.add(
        UserProfile(
            user_id=user.id,
            skills=["C#", ".NET"],
            target_job_titles=["Backend Developer"],
        )
    )
    old_high = _job(
        "old-high",
        "Backend Developer",
        "C# .NET remote role",
        datetime(2026, 12, 1, tzinfo=timezone.utc),
    )
    newer_low_1 = _job(
        "new-low-1",
        "Nurse",
        "health care role",
        datetime(2026, 12, 12, tzinfo=timezone.utc),
    )
    newer_low_2 = _job(
        "new-low-2",
        "Driver",
        "logistics role",
        datetime(2026, 12, 13, tzinfo=timezone.utc),
    )
    db_session.add_all([old_high, newer_low_1, newer_low_2])
    db_session.commit()

    response = client.get("/api/jobs/matches", headers=auth_headers)

    assert response.status_code == 200
    items = response.json()["items"]
    assert [item["title"] for item in items] == ["Backend Developer"]

    # hide_tracked bu ilanı (başvuru kaydı oluşturulunca) elemeli.
    db_session.add(
        Application(
            user_id=user.id,
            job_id=old_high.id,
            job_title=old_high.title,
            company=old_high.company,
            application_url=old_high.application_url,
            source=old_high.source,
            status="applied",
        )
    )
    db_session.commit()

    hidden = client.get(
        "/api/jobs/matches?hide_tracked=true", headers=auth_headers
    )
    assert hidden.status_code == 200
    assert hidden.json()["items"] == []


def test_source_filter_and_similar_jobs(client, db_session, auth_headers):
    base = _job(
        "base-1",
        "Backend Developer",
        "C# .NET role",
        datetime(2026, 12, 1, tzinfo=timezone.utc),
    )
    similar = _job(
        "similar-1",
        "Backend Engineer",
        "Python role",
        datetime(2026, 12, 2, tzinfo=timezone.utc),
    )
    similar.skills = ["C#", "Docker"]
    other_source = _job(
        "other-1",
        "Designer",
        "design role",
        datetime(2026, 12, 3, tzinfo=timezone.utc),
    )
    other_source.source = "other"
    db_session.add_all([base, similar, other_source])
    db_session.commit()

    filtered = client.get("/api/jobs?source=test", headers=auth_headers)
    assert filtered.status_code == 200
    assert filtered.json()["total"] == 2

    other = client.get("/api/jobs?source=other", headers=auth_headers)
    assert other.json()["total"] == 1

    similar_response = client.get(
        f"/api/jobs/{base.id}/similar", headers=auth_headers
    )
    assert similar_response.status_code == 200
    titles = [item["title"] for item in similar_response.json()]
    assert titles == ["Backend Engineer"]


def test_matches_dedupe_same_title_company_across_sources(
    client, db_session, user, auth_headers
):
    jobs_route._MATCH_CACHE.clear()
    db_session.add(
        UserProfile(
            user_id=user.id,
            skills=["C#", ".NET"],
            target_job_titles=["Backend Developer"],
        )
    )
    first = _job(
        "dupe-1",
        "Backend Developer",
        "C# .NET role",
        datetime(2026, 12, 1, tzinfo=timezone.utc),
    )
    second = _job(
        "dupe-2",
        "Backend Developer",
        "C# .NET role",
        datetime(2026, 12, 2, tzinfo=timezone.utc),
    )
    second.source = "arbeitnow"
    db_session.add_all([first, second])
    db_session.commit()

    response = client.get("/api/jobs/matches", headers=auth_headers)

    assert response.status_code == 200
    assert response.json()["total"] == 1


def test_skill_aliases_expand_matching():
    from types import SimpleNamespace

    from app.services.job_matcher import calculate_job_match

    profile = SimpleNamespace(
        skills=["Kubernetes", "Tailwind CSS", ".NET"],
        target_job_titles=[],
        experience_level=None,
        preferred_locations=[],
        work_modes=[],
        open_to_relocation=False,
    )
    job = SimpleNamespace(
        title="Platform Engineer",
        description="We use k8s, tailwindcss and dotnet services daily.",
        skills=[],
        experience_level=None,
        location=None,
        country=None,
        work_mode=None,
    )

    result = calculate_job_match(profile, job)

    assert set(result["matched_skills"]) == {
        "Kubernetes",
        "Tailwind CSS",
        ".NET",
    }


def test_similar_jobs_are_cached(client, db_session, auth_headers):
    jobs_route._SIMILAR_CACHE.clear()
    base = _job(
        "cache-base",
        "Backend Developer",
        "C# .NET role",
        datetime(2026, 12, 1, tzinfo=timezone.utc),
    )
    similar = _job(
        "cache-similar",
        "Backend Engineer",
        "Python role",
        datetime(2026, 12, 2, tzinfo=timezone.utc),
    )
    similar.skills = ["C#", "Docker"]
    db_session.add_all([base, similar])
    db_session.commit()

    first = client.get(f"/api/jobs/{base.id}/similar", headers=auth_headers)
    assert first.status_code == 200
    assert len(first.json()) == 1

    late = _job(
        "cache-late",
        "Backend Engineer",
        "C# role",
        datetime(2026, 12, 3, tzinfo=timezone.utc),
    )
    late.skills = ["C#", ".NET"]
    db_session.add(late)
    db_session.commit()

    second = client.get(f"/api/jobs/{base.id}/similar", headers=auth_headers)
    assert second.status_code == 200
    assert len(second.json()) == 1

