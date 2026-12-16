import httpx
from fastapi.testclient import TestClient

import app.services.email as email_service
from app.core.config import settings
from app.models.user import User
from app.services.email import email_configured, send_email


class _FakeResponse:
    def raise_for_status(self) -> None:
        return None


def test_send_email_without_provider_returns_false(monkeypatch) -> None:
    monkeypatch.setattr(settings, "resend_api_key", None)
    monkeypatch.setattr(settings, "brevo_api_key", None)
    monkeypatch.setattr(settings, "smtp_host", None)

    assert email_configured() is False
    assert send_email("a@example.com", "Konu", "Govde") is False


def test_send_email_via_resend(monkeypatch) -> None:
    captured: dict = {}

    def fake_post(url, **kwargs):
        captured["url"] = url
        captured["kwargs"] = kwargs
        return _FakeResponse()

    monkeypatch.setattr(settings, "resend_api_key", "re_test_key")
    monkeypatch.setattr(settings, "brevo_api_key", None)
    monkeypatch.setattr(settings, "smtp_host", None)
    monkeypatch.setattr(settings, "email_from", "JobHunter <merhaba@example.com>")
    monkeypatch.setattr(email_service.httpx, "post", fake_post)

    assert email_configured() is True
    assert send_email("user@example.com", "Merhaba", "Govde metni") is True

    assert captured["url"] == "https://api.resend.com/emails"
    headers = captured["kwargs"]["headers"]
    assert headers["Authorization"] == "Bearer re_test_key"
    payload = captured["kwargs"]["json"]
    assert payload["from"] == "JobHunter <merhaba@example.com>"
    assert payload["to"] == ["user@example.com"]
    assert payload["subject"] == "Merhaba"
    assert payload["text"] == "Govde metni"


def test_forgot_password_dev_token_depends_on_provider(
    client: TestClient, user: User, monkeypatch
) -> None:
    # Saglayici yok: dev token doner (mevcut davranis).
    monkeypatch.setattr(settings, "resend_api_key", None)
    monkeypatch.setattr(settings, "brevo_api_key", None)
    monkeypatch.setattr(settings, "smtp_host", None)
    response = client.post(
        "/api/auth/forgot-password", json={"email": user.email}
    )
    assert response.status_code == 200, response.text
    assert response.json().get("dev_token")

    # Resend tanimli: gercek e-posta gider, dev token gizlenir.
    monkeypatch.setattr(settings, "resend_api_key", "re_test_key")
    monkeypatch.setattr(settings, "brevo_api_key", None)
    monkeypatch.setattr(
        email_service.httpx, "post", lambda url, **kwargs: _FakeResponse()
    )
    response = client.post(
        "/api/auth/forgot-password", json={"email": user.email}
    )
    assert response.status_code == 200, response.text
    assert response.json().get("dev_token") is None

def test_send_email_via_brevo(monkeypatch) -> None:
    captured: dict = {}

    def fake_post(url, **kwargs):
        captured["url"] = url
        captured["kwargs"] = kwargs
        return _FakeResponse()

    monkeypatch.setattr(settings, "resend_api_key", None)
    monkeypatch.setattr(settings, "brevo_api_key", "xkeysib-test")
    monkeypatch.setattr(settings, "smtp_host", None)
    monkeypatch.setattr(settings, "email_from", "ben@gmail.com")
    monkeypatch.setattr(email_service.httpx, "post", fake_post)

    assert email_configured() is True
    assert send_email("user@example.com", "Dogrulama", "Kod: 123456") is True

    assert captured["url"] == "https://api.brevo.com/v3/smtp/email"
    headers = captured["kwargs"]["headers"]
    assert headers["api-key"] == "xkeysib-test"
    payload = captured["kwargs"]["json"]
    assert payload["sender"]["email"] == "ben@gmail.com"
    assert payload["to"] == [{"email": "user@example.com"}]
    assert payload["textContent"] == "Kod: 123456"
