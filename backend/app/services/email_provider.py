"""Customer-order mail. A send is successful only when the provider accepts the message."""

from __future__ import annotations

import smtplib
from email.message import EmailMessage

from app.core.config import settings


class EmailNotConfigured(Exception):
    """No SMTP host or sender is configured."""


class EmailSendFailed(Exception):
    """The provider rejected the message or could not be reached."""


def provider_name() -> str:
    if settings.smtp_host.strip() and settings.smtp_from.strip():
        return "smtp"
    return "unconfigured"


def send_mail(*, recipient: str, subject: str, body: str) -> str:
    """Hand the message to the configured provider. Raises unless the provider confirms."""
    name = provider_name()
    if name != "smtp":
        raise EmailNotConfigured("Email sending is not configured.")
    message = EmailMessage()
    message["From"] = settings.smtp_from.strip()
    message["To"] = recipient
    message["Subject"] = subject
    message.set_content(body)
    try:
        with smtplib.SMTP(settings.smtp_host.strip(), settings.smtp_port, timeout=20) as client:
            if settings.smtp_use_tls:
                client.starttls()
            if settings.smtp_username:
                client.login(settings.smtp_username, settings.smtp_password)
            refused = client.send_message(message)
    except EmailNotConfigured:
        raise
    except Exception as exc:
        raise EmailSendFailed("The mail provider did not accept the message.") from exc
    if refused:
        raise EmailSendFailed("The mail provider did not accept the message.")
    return name
