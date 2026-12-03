"""SMTP, for local development with Mailpit. Plain text with an HTML alternative."""

from __future__ import annotations

import smtplib
import ssl
from email.message import EmailMessage as MimeMessage
from email.utils import formatdate, make_msgid, parseaddr

from app.modules.notifications.templates import EmailMessage

SMTPS_PORT = 465


class InsecureSmtpError(RuntimeError):
    """The server offers no TLS, so credentials would travel in clear text."""


class SmtpEmailSender:
    def __init__(
        self,
        *,
        host: str,
        port: int,
        from_address: str,
        username: str | None = None,
        password: str | None = None,
        timeout: float = 10.0,
    ) -> None:
        self._host = host
        self._port = port
        self._from = from_address
        self._username = username
        self._password = password
        self._timeout = timeout

    def send(self, recipient: str, message: EmailMessage, *, idempotency_key: str) -> str | None:
        mime = MimeMessage()
        mime["From"] = self._from
        mime["To"] = recipient
        mime["Subject"] = message.subject
        mime["Date"] = formatdate(localtime=False)
        mime["Message-ID"] = make_msgid(domain=parseaddr(self._from)[1].rpartition("@")[2] or None)
        mime.set_content(message.text_body)
        if message.html_body is not None:
            mime.add_alternative(message.html_body, subtype="html")

        context = ssl.create_default_context()
        if self._port == SMTPS_PORT:
            with smtplib.SMTP_SSL(self._host, self._port, timeout=self._timeout, context=context) as smtp:
                self._deliver(smtp, mime)
            return None
        with smtplib.SMTP(self._host, self._port, timeout=self._timeout) as smtp:
            smtp.ehlo()
            if smtp.has_extn("starttls"):
                smtp.starttls(context=context)
                smtp.ehlo()
            elif self._username:
                raise InsecureSmtpError("SMTP server does not offer STARTTLS; refusing to send credentials")
            self._deliver(smtp, mime)
        return None

    def _deliver(self, smtp: smtplib.SMTP, mime: MimeMessage) -> None:
        if self._username:
            smtp.login(self._username, self._password or "")
        smtp.send_message(mime)
