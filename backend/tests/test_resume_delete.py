import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.security import create_access_token, hash_password
from app.models.user import User


@pytest.fixture(autouse=True)
def _upload_tmp_dir(tmp_path, monkeypatch):
    monkeypatch.setattr(settings, "upload_dir", str(tmp_path))


def _pdf_bytes(text: str) -> bytes:
    content = f"BT /F1 12 Tf 72 720 Td ({text}) Tj ET\n".encode("latin-1")
    objects = [
        b"<</Type/Catalog/Pages 2 0 R>>",
        b"<</Type/Pages/Kids[3 0 R]/Count 1>>",
        b"<</Type/Page/Parent 2 0 R/MediaBox[0 0 612 792]/Contents 4 0 R/Resources<</Font<</F1 5 0 R>>>>>>",
        b"<</Length " + str(len(content)).encode() + b">>stream\n" + content + b"endstream",
        b"<</Type/Font/Subtype/Type1/BaseFont/Helvetica>>",
    ]
    out = bytearray(b"%PDF-1.4\n")
    offsets = []
    for index, body in enumerate(objects, start=1):
        offsets.append(len(out))
        out += f"{index} 0 obj".encode() + body + b"endobj\n"
    xref = len(out)
    out += f"xref\n0 {len(objects) + 1}\n0000000000 65535 f \n".encode()
    for offset in offsets:
        out += f"{offset:010d} 00000 n \n".encode()
    out += (
        f"trailer<</Size {len(objects) + 1}/Root 1 0 R>>\n"
        f"startxref\n{xref}\n%%EOF"
    ).encode()
    return bytes(out)


def _upload(client: TestClient, headers: dict) -> str:
    response = client.post(
        "/api/resumes/upload",
        files={"file": ("cv.pdf", _pdf_bytes("Jane Doe Python Developer"), "application/pdf")},
        headers=headers,
    )
    assert response.status_code == 200, response.text
    return response.json()["id"]


def test_delete_own_resume(
    client: TestClient, auth_headers: dict, db_session: Session
) -> None:
    resume_id = _upload(client, auth_headers)

    deleted = client.delete(f"/api/resumes/{resume_id}", headers=auth_headers)
    assert deleted.status_code == 200, deleted.text
    assert deleted.json()["deleted"] is True

    listed = client.get("/api/resumes", headers=auth_headers)
    assert listed.status_code == 200
    assert listed.json() == []

    again = client.delete(f"/api/resumes/{resume_id}", headers=auth_headers)
    assert again.status_code == 404


def test_cannot_delete_other_users_resume(
    client: TestClient, auth_headers: dict, db_session: Session
) -> None:
    resume_id = _upload(client, auth_headers)

    other = User(
        email="other@example.com",
        hashed_password=hash_password("password123"),
    )
    db_session.add(other)
    db_session.commit()
    db_session.refresh(other)
    other_headers = {"Authorization": f"Bearer {create_access_token(str(other.id))}"}

    response = client.delete(f"/api/resumes/{resume_id}", headers=other_headers)
    assert response.status_code == 404

    # Sahibi hala gorebiliyor.
    listed = client.get("/api/resumes", headers=auth_headers)
    assert len(listed.json()) == 1
