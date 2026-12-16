import logging
import smtplib
from email.message import EmailMessage

import httpx

from app.core.config import settings

logger = logging.getLogger(__name__)

RESEND_API_URL = "https://api.resend.com/emails"
BREVO_API_URL = "https://api.brevo.com/v3/smtp/email"
DEFAULT_FROM = "onboarding@resend.dev"


def smtp_configured() -> bool:
    return bool(settings.smtp_host)


def email_configured() -> bool:
    """Resend, Brevo veya SMTP tanimli mi? Degilse dev-token modu."""

    return bool(settings.resend_api_key or settings.brevo_api_key or settings.smtp_host)


def _from_address() -> str:
    return settings.email_from or settings.smtp_from or DEFAULT_FROM


def _from_email() -> str:
    """Brevo sender.email icin yalnizca adresi dondurur."""
    raw = _from_address().strip()
    if "<" in raw and ">" in raw:
        return raw.split("<", 1)[1].split(">", 1)[0].strip()
    return raw


def _send_via_resend(to: str, subject: str, body: str) -> bool:
    try:
        response = httpx.post(
            RESEND_API_URL,
            headers={
                "Authorization": f"Bearer {settings.resend_api_key}",
                "Content-Type": "application/json",
            },
            json={
                "from": _from_address(),
                "to": [to],
                "subject": subject,
                "text": body,
            },
            timeout=15.0,
        )
        response.raise_for_status()
        return True
    except Exception:
        logger.exception("Resend e-postasi gonderilemedi: %s", to)
        return False


def _send_via_brevo(to: str, subject: str, body: str) -> bool:
    try:
        response = httpx.post(
            BREVO_API_URL,
            headers={
                "api-key": settings.brevo_api_key or "",
                "Content-Type": "application/json",
                "Accept": "application/json",
            },
            json={
                "sender": {"email": _from_email()},
                "to": [{"email": to}],
                "subject": subject,
                "textContent": body,
            },
            timeout=15.0,
        )
        response.raise_for_status()
        return True
    except Exception:
        logger.exception("Brevo e-postasi gonderilemedi: %s", to)
        return False


def _send_via_smtp(to: str, subject: str, body: str) -> bool:
    message = EmailMessage()
    message["From"] = settings.smtp_from or settings.email_from or "no-reply@jobhunter.ai"
    message["To"] = to
    message["Subject"] = subject
    message.set_content(body)

    try:
        with smtplib.SMTP(
            settings.smtp_host,
            settings.smtp_port,
            timeout=10,
        ) as server:
            if settings.smtp_use_tls:
                server.starttls()

            if settings.smtp_username and settings.smtp_password:
                server.login(
                    settings.smtp_username,
                    settings.smtp_password,
                )

            server.send_message(message)

        return True
    except Exception:  # pragma: no cover - ag hatalari test edilmez
        logger.exception("E-posta gonderilemedi: %s", to)
        return False


def send_email(to: str, subject: str, body: str) -> bool:
    """E-posta gonderir.

    Siralama: Resend (API anahtari varsa) -> SMTP -> yalnizca log.
    Hicbir saglayici tanimli degilse ag cagrisi yapmadan icerigi loglar
    ve False doner; gonderim hatasi uygulamayi cokertmez.
    """

    if settings.resend_api_key:
        return _send_via_resend(to, subject, body)

    if settings.brevo_api_key:
        return _send_via_brevo(to, subject, body)

    if smtp_configured():
        return _send_via_smtp(to, subject, body)

    logger.info(
        "[email:dev] To: %s | Subject: %s\n%s",
        to,
        subject,
        body,
    )
    return False
