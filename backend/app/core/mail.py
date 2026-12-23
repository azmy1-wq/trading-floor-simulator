"""Sending emails through the SMTP server named in the settings."""

import logging
import smtplib
from email.message import EmailMessage

from app.core.config import get_settings
from app.core.errors import UnavailableError

logger = logging.getLogger(__name__)
TIMEOUT = 10


def _connect() -> smtplib.SMTP:
    settings = get_settings()
    server = smtplib.SMTP(settings.smtp_host, settings.smtp_port, timeout=TIMEOUT)
    if settings.smtp_starttls:
        server.starttls()
    if settings.smtp_user and settings.smtp_password:
        server.login(settings.smtp_user, settings.smtp_password.get_secret_value())
    return server


def check_available() -> None:
    """Fails with a clear message instead of promising an email that cannot leave."""
    if not get_settings().smtp_host:
        raise UnavailableError("This platform cannot send emails. Ask an administrator for help.")
    try:
        _connect().quit()
    except (OSError, smtplib.SMTPException) as error:
        logger.warning("The mail server does not answer: %s", error)
        raise UnavailableError("Emails cannot be sent right now. Try again later.") from error


def send(to: str, subject: str, body: str) -> None:
    message = EmailMessage()
    message["From"], message["To"] = get_settings().mail_from, to
    message["Subject"] = subject
    message.set_content(body)
    try:
        with _connect() as server:
            server.send_message(message)
    except (OSError, smtplib.SMTPException):
        # The address stays out of the logs.
        logger.exception("An email could not be sent: %s", subject)
