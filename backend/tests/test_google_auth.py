import httpx
from fastapi.testclient import TestClient

from app.core.config import settings


class _FakeResponse:
    def __init__(self, payload, status_code=200):
        self._payload = payload
        self.status_code = status_code

    def raise_for_status(self):
        if self.status_code >= 400:
            raise httpx.HTTPStatusError("err", request=None, response=None)

    def json(self):
        return self._payload


def test_google_login_creates_user(client: TestClient, monkeypatch) -> None:
    monkeypatch.setattr(settings, "google_client_id", "test-client")

    def fake_get(url, params=None, timeout=None):
        assert params["id_token"] == "good-token"
        return _FakeResponse(
            {
                "aud": "test-client",
                "sub": "google-123",
                "email": "newgoogle@example.com",
                "email_verified": "true",
            }
        )

    monkeypatch.setattr(httpx, "get", fake_get)

    response = client.post("/api/auth/google", json={"credential": "good-token"})
    assert response.status_code == 200, response.text
    data = response.json()
    assert "access_token" in data
    assert "refresh_token" in data
