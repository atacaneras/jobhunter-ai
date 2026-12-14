import uuid

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.models.profile import UserProfile
from app.models.resume import Resume
from app.models.user import User

CV_TEXT = """
Ahmet Yilmaz
Backend Developer
Skills: Python, Django, PostgreSQL, Docker, React
Deneyim: 3+ yil Python, Django, PostgreSQL, Docker ve React ile backend gelistirme.
Berlin, Germany merkezli remote calisma.
"""


def _profile(db_session: Session, user: User) -> UserProfile:
    return (
        db_session.query(UserProfile)
        .filter(UserProfile.user_id == user.id)
        .first()
    )


def test_import_from_text_applies_skills(
    client: TestClient, auth_headers: dict, db_session: Session, user: User
) -> None:
    response = client.post(
        "/api/profile/import-from-resume",
        json={"text": CV_TEXT},
        headers=auth_headers,
    )

    assert response.status_code == 200, response.text
    body = response.json()
    applied_skills = [s.lower() for s in body["applied"].get("skills", [])]
    assert "python" in applied_skills
    assert "react" in applied_skills

    profile = _profile(db_session, user)
    assert profile is not None
    assert "python" in [s.lower() for s in profile.skills or []]


def test_import_second_run_skips_existing(
    client: TestClient, auth_headers: dict
) -> None:
    first = client.post(
        "/api/profile/import-from-resume",
        json={"text": CV_TEXT},
        headers=auth_headers,
    )
    assert first.status_code == 200

    second = client.post(
        "/api/profile/import-from-resume",
        json={"text": CV_TEXT},
        headers=auth_headers,
    )
    assert second.status_code == 200, second.text
    assert "skills" in second.json()["skipped_fields"]


def test_import_from_resume_and_not_found(
    client: TestClient,
    auth_headers: dict,
    db_session: Session,
    user: User,
) -> None:
    resume = Resume(
        user_id=user.id,
        original_filename="cv.pdf",
        stored_filename=f"{uuid.uuid4()}.pdf",
        content_type="application/pdf",
        file_size=len(CV_TEXT.encode()),
        extracted_text=CV_TEXT,
    )
    db_session.add(resume)
    db_session.commit()

    response = client.post(
        "/api/profile/import-from-resume",
        json={"resume_id": str(resume.id)},
        headers=auth_headers,
    )
    assert response.status_code == 200, response.text

    missing = client.post(
        "/api/profile/import-from-resume",
        json={"resume_id": str(uuid.uuid4())},
        headers=auth_headers,
    )
    assert missing.status_code == 404


def test_import_requires_text(
    client: TestClient, auth_headers: dict
) -> None:
    response = client.post(
        "/api/profile/import-from-resume",
        json={},
        headers=auth_headers,
    )
    assert response.status_code == 400
