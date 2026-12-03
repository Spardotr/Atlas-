import pytest

from app.modules.notifications.senders import smtp as smtp_module
from app.modules.notifications.senders.smtp import InsecureSmtpError, SmtpEmailSender
from app.modules.notifications.templates import EmailMessage

MESSAGE = EmailMessage(subject="Nueva postulación", text_body="Tienes una postulación nueva.")


class FakeSmtp:
    """Stands in for smtplib.SMTP and records the conversation."""

    def __init__(self, extensions):
        self.extensions = extensions
        self.calls = []
        self.messages = []

    def __call__(self, host, port, timeout):
        self.calls.append(("connect", host, port))
        return self

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False

    def ehlo(self):
        self.calls.append("ehlo")

    def has_extn(self, name):
        return name in self.extensions

    def starttls(self, context):
        self.calls.append("starttls")

    def login(self, user, password):
        self.calls.append(("login", user))

    def send_message(self, message):
        self.calls.append("send")
        self.messages.append(message)


def _install(monkeypatch, extensions=()):
    fake = FakeSmtp(set(extensions))
    monkeypatch.setattr(smtp_module.smtplib, "SMTP", fake)
    return fake


def test_smtp_sender_sends_a_plain_text_message(monkeypatch):
    smtp = _install(monkeypatch)
    sender = SmtpEmailSender(host="mailpit", port=1025, from_address="Atlas <no-reply@atlas.localhost>")

    sender.send("director@unal.edu.co", MESSAGE, idempotency_key="outbox-1")

    assert smtp.calls == [("connect", "mailpit", 1025), "ehlo", "send"]
    message = smtp.messages[0]
    assert message["From"] == "Atlas <no-reply@atlas.localhost>"
    assert message["To"] == "director@unal.edu.co"
    assert message["Subject"] == "Nueva postulación"
    assert message["Message-ID"].endswith("@atlas.localhost>")
    assert message.get_content().strip() == "Tienes una postulación nueva."


def test_smtp_sender_upgrades_to_tls_before_logging_in(monkeypatch):
    smtp = _install(monkeypatch, extensions={"starttls"})
    sender = SmtpEmailSender(host="smtp.example.org", port=587, from_address="a@x.org", username="u", password="p")

    sender.send("director@unal.edu.co", MESSAGE, idempotency_key="outbox-1")

    assert smtp.calls == [("connect", "smtp.example.org", 587), "ehlo", "starttls", "ehlo", ("login", "u"), "send"]


def test_smtp_sender_never_sends_credentials_without_tls(monkeypatch):
    smtp = _install(monkeypatch)
    sender = SmtpEmailSender(host="smtp.example.org", port=587, from_address="a@x.org", username="u", password="p")

    with pytest.raises(InsecureSmtpError):
        sender.send("director@unal.edu.co", MESSAGE, idempotency_key="outbox-1")

    assert ("login", "u") not in smtp.calls
    assert "send" not in smtp.calls


def test_smtp_sender_adds_the_html_version_as_an_alternative(monkeypatch):
    smtp = _install(monkeypatch)
    sender = SmtpEmailSender(host="mailpit", port=1025, from_address="a@x.org")

    sender.send(
        "director@unal.edu.co",
        EmailMessage(subject="s", text_body="texto", html_body="<p>html</p>"),
        idempotency_key="outbox-1",
    )

    message = smtp.messages[0]
    assert message.get_body(("plain",)).get_content().strip() == "texto"
    assert message.get_body(("html",)).get_content().strip() == "<p>html</p>"
