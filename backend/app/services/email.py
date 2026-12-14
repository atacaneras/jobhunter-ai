import logging
import smtplib
from email.message import EmailMessage

from app.core.config import settings

logger = logging.getLogger(__name__)


def smtp_configured() -> bool:
    """SMTP ayarları tanımlı mı? Tanımlı değilse e-postalar sadece loglanır."""

    return bool(settings.smtp_host)


def send_email(to: str, subject: str, body: str) -> bool:
    """E-posta gönderir.

    SMTP yapılandırılmamışsa ağ çağrısı yapmadan içeriği loglar ve False
    döner. Gönderim hatası uygulamayı çökertmez.
    """

    if not smtp_configured():
        logger.info(
            "[email:dev] To: %s | Subject: %s\n%s",
            to,
            subject,
            body,
        )
        return False

    message = EmailMessage()
    message["From"] = settings.smtp_from or "no-reply@jobhunter.ai"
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
    except Exception:  # pragma: no cover - ağ hataları test edilmez
        logger.exception("E-posta gönderilemedi: %s", to)
        return False
