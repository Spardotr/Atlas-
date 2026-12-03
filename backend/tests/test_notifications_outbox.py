"""Phase 9: the outbox and the worker's rules, with the console sender."""

from datetime import datetime, timedelta, timezone

import pytest
from psycopg.errors import CheckViolation

from app.modules.notifications.senders import (
    DailyQuotaExceeded,
    PermanentDeliveryError,
    SendingSuspended,
    TemporaryDeliveryError,
)
from app.modules.notifications.senders.console import ConsoleSender
from app.modules.notifications.service import (
    MAX_ATTEMPTS,
    NotificationService,
    OutboxDispatcher,
    RecipientPolicy,
    retry_delay,
)
from app.modules.notifications.templates import EmailMessage
from tests.factories import insert_row

TEMPLATES = {
    "greeting": lambda payload: EmailMessage(subject="Saludo", text_body=f"Hola, {payload['who']}"),
}
EVERYONE = RecipientPolicy(allow_all=True)


class FailingSender(ConsoleSender):
    """Raises the given errors, one per call, and then delivers."""

    def __init__(self, *errors):
        super().__init__()
        self.errors = list(errors)
        self.keys = []

    def send(self, recipient, message, *, idempotency_key):
        self.keys.append(idempotency_key)
        if self.errors:
            raise self.errors.pop(0)
        return super().send(recipient, message, idempotency_key=idempotency_key)


@pytest.fixture
def notifications(db, clock):
    return NotificationService(db, clock, TEMPLATES)


@pytest.fixture
def enqueue(notifications):
    def _enqueue(recipient="director@unal.edu.co", **kwargs):
        return notifications.enqueue(recipient=recipient, template="greeting", payload={"who": "equipo"}, **kwargs)

    return _enqueue


@pytest.fixture
def dispatcher(db, clock):
    def _build(sender, *, recipients=EVERYONE, notices_allowed=lambda email: True, **kwargs):
        return OutboxDispatcher(
            db, clock, sender, TEMPLATES, recipients=recipients, notices_allowed=notices_allowed, **kwargs
        )

    return _build


def _outbox(conn, email_id):
    return conn.execute(
        "SELECT status, attempts, last_error, sent_at, next_attempt_at, provider_message_id "
        "FROM outbox_email WHERE id = %s",
        (email_id,),
    ).fetchone()


# Writing to the outbox -------------------------------------------------------------------------


def test_enqueue_writes_the_email_to_the_outbox(enqueue, conn):
    email_id = enqueue()

    row = conn.execute(
        "SELECT recipient, template, payload, purpose, status FROM outbox_email WHERE id = %s", (email_id,)
    ).fetchone()
    assert row == {
        "recipient": "director@unal.edu.co",
        "template": "greeting",
        "payload": {"who": "equipo"},
        "purpose": "application",
        "status": "pending",
    }


def test_enqueue_rolls_back_with_the_callers_transaction(db, conn, enqueue):
    with pytest.raises(RuntimeError), db.transaction():
        enqueue()
        raise RuntimeError("the caller's operation fails")

    assert conn.execute("SELECT count(*) AS n FROM outbox_email").fetchone()["n"] == 0


def test_enqueue_rejects_unknown_templates_and_purposes(notifications, enqueue):
    with pytest.raises(ValueError, match="Unknown email template"):
        notifications.enqueue(recipient="a@unal.edu.co", template="nope", payload={})
    with pytest.raises(ValueError, match="Unknown email purpose"):
        enqueue(purpose="marketing")


def test_a_pending_email_always_has_a_recipient(conn):
    with pytest.raises(CheckViolation), conn.transaction():
        insert_row(conn, "outbox_email", {"recipient": None, "template": "greeting"})


# Delivering ------------------------------------------------------------------------------------


def test_phase9_a_delivered_email_is_sent_with_the_providers_id(enqueue, dispatcher, conn, clock):
    email_id = enqueue()
    sender = ConsoleSender()
    worker = dispatcher(sender)

    assert worker.dispatch_pending() == 1

    (sent,) = sender.sent
    assert (sent.recipient, sent.message.text_body) == ("director@unal.edu.co", "Hola, equipo")
    row = _outbox(conn, email_id)
    assert (row["status"], row["attempts"], row["last_error"]) == ("sent", 1, None)
    assert row["provider_message_id"] == f"console-outbox-{email_id}"
    assert row["sent_at"] == clock.now()
    assert worker.dispatch_pending() == 0


def test_phase9_every_attempt_of_an_email_uses_the_same_idempotency_key(enqueue, dispatcher, conn, clock):
    email_id = enqueue()
    sender = FailingSender(TemporaryDeliveryError("429 rate_limit_exceeded"), TemporaryDeliveryError("500 application_error"))
    worker = dispatcher(sender)

    for _ in range(3):
        worker.dispatch_pending()
        clock.set(clock.now() + timedelta(hours=1))

    assert sender.keys == [f"outbox-{email_id}"] * 3
    assert len(sender.sent) == 1, "a retry does not produce a second email"
    assert _outbox(conn, email_id)["status"] == "sent"


def test_phase9_a_crash_after_sending_repeats_the_key_and_not_the_email(enqueue, dispatcher, conn, monkeypatch):
    """The provider remembers the key for 24 hours: the second request delivers nothing new."""
    email_id = enqueue()
    sender = FailingSender()
    worker = dispatcher(sender)

    from app.modules.notifications import repository

    def crash(*args, **kwargs):
        raise SystemExit("killed before saving")

    with monkeypatch.context() as patch, pytest.raises(SystemExit):
        patch.setattr(repository, "mark_sent", crash)
        worker.dispatch_pending()
    assert _outbox(conn, email_id)["status"] == "pending"

    worker.dispatch_pending()

    assert sender.keys == [f"outbox-{email_id}"] * 2
    assert _outbox(conn, email_id)["status"] == "sent"


# Errors ----------------------------------------------------------------------------------------


def test_phase9_a_temporary_error_is_retried_later(enqueue, dispatcher, conn, clock):
    email_id = enqueue()
    worker = dispatcher(FailingSender(TemporaryDeliveryError("500 application_error")))

    assert worker.dispatch_pending() == 1
    row = _outbox(conn, email_id)
    assert (row["status"], row["attempts"], row["last_error"]) == ("pending", 1, "500 application_error")
    assert row["next_attempt_at"] == clock.now() + timedelta(seconds=30)
    assert worker.dispatch_pending() == 0, "a deferred email waits for its next attempt"


def test_phase9_retry_after_is_respected_and_holds_the_other_emails(enqueue, dispatcher, conn, clock):
    first = enqueue()
    enqueue(recipient="otra@unal.edu.co")
    sender = FailingSender(TemporaryDeliveryError("429 rate_limit_exceeded", retry_after=120))
    worker = dispatcher(sender)

    worker.dispatch_pending()
    assert _outbox(conn, first)["next_attempt_at"] == clock.now() + timedelta(seconds=120)
    assert len(sender.keys) == 1, "the limit is shared: the next email waits too"

    clock.set(clock.now() + timedelta(seconds=121))
    assert worker.dispatch_pending() == 2


def test_phase9_unexpected_errors_are_temporary_and_keep_no_message(enqueue, dispatcher, conn):
    email_id = enqueue()

    dispatcher(FailingSender(ConnectionRefusedError("director@unal.edu.co refused"))).dispatch_pending()

    row = _outbox(conn, email_id)
    assert (row["status"], row["last_error"]) == ("pending", "ConnectionRefusedError")


def test_phase9_gives_up_after_eight_attempts(dispatcher, conn):
    assert MAX_ATTEMPTS == 8
    email_id = insert_row(
        conn,
        "outbox_email",
        {
            "recipient": "a@unal.edu.co",
            "template": "greeting",
            "payload": '{"who": "x"}',
            "attempts": 7,
            "next_attempt_at": datetime(2026, 1, 1, tzinfo=timezone.utc),
        },
    )

    dispatcher(FailingSender(TemporaryDeliveryError("500 application_error"))).dispatch_pending()

    row = _outbox(conn, email_id)
    assert (row["status"], row["attempts"]) == ("failed", 8)


def test_phase9_retries_grow_and_fit_in_the_24_hours_of_the_idempotency_key():
    delays = [retry_delay(attempt) for attempt in range(1, MAX_ATTEMPTS)]

    assert delays == sorted(delays)
    assert sum(delays, timedelta()) < timedelta(hours=24)
    assert sum(delays[:2], timedelta()) < timedelta(minutes=5), "two retries within HU-18's five minutes"


def test_phase9_a_permanent_error_fails_without_retrying(enqueue, dispatcher, conn):
    email_id = enqueue()
    sender = FailingSender(PermanentDeliveryError("403 validation_error"))
    worker = dispatcher(sender)

    worker.dispatch_pending()

    row = _outbox(conn, email_id)
    assert (row["status"], row["last_error"]) == ("failed", "403 validation_error")
    assert worker.dispatch_pending() == 0


def test_phase9_daily_quota_moves_the_email_past_midnight_utc_without_counting(enqueue, dispatcher, conn, clock):
    email_id = enqueue()
    worker = dispatcher(FailingSender(DailyQuotaExceeded("429 daily_quota_exceeded")))

    worker.dispatch_pending()  # 19 November 2026, 15:00 UTC

    row = _outbox(conn, email_id)
    assert (row["status"], row["attempts"], row["last_error"]) == ("pending", 0, "429 daily_quota_exceeded")
    assert row["next_attempt_at"] == datetime(2026, 11, 20, 0, 1, tzinfo=timezone.utc)


def test_phase9_monthly_quota_pauses_sending_and_keeps_the_emails_pending(enqueue, dispatcher, conn, clock):
    first, second = enqueue(), enqueue(recipient="otra@unal.edu.co")
    sender = FailingSender(SendingSuspended("429 monthly_quota_exceeded"))
    worker = dispatcher(sender)

    assert worker.dispatch_pending() == 0
    assert worker.dispatch_pending() == 0, "paused: it does not try the next one"
    assert len(sender.keys) == 1
    for email_id in (first, second):
        row = _outbox(conn, email_id)
        assert (row["status"], row["attempts"]) == ("pending", 0)

    clock.set(clock.now() + timedelta(hours=1, seconds=1))
    assert worker.dispatch_pending() == 2, "it tries again later, when the team may have extended the quota"


def test_phase9_a_template_from_a_newer_version_waits_for_the_new_worker(db, clock, dispatcher, conn):
    newer = NotificationService(db, clock, {**TEMPLATES, "brand_new": TEMPLATES["greeting"]})
    email_id = newer.enqueue(recipient="a@unal.edu.co", template="brand_new", payload={})

    dispatcher(ConsoleSender()).dispatch_pending()

    row = _outbox(conn, email_id)
    assert (row["status"], row["last_error"]) == ("pending", "unknown_template")


def test_phase9_an_incomplete_payload_fails_instead_of_sending_a_broken_email(notifications, dispatcher, conn):
    email_id = notifications.enqueue(recipient="a@unal.edu.co", template="greeting", payload={})
    sender = ConsoleSender()

    dispatcher(sender).dispatch_pending()

    assert not sender.sent
    row = _outbox(conn, email_id)
    assert (row["status"], row["last_error"]) == ("failed", "template_error KeyError")


# Who may receive -------------------------------------------------------------------------------


def test_phase9_a_recipient_outside_the_list_is_skipped_without_calling_the_provider(enqueue, dispatcher, conn):
    outside, inside = enqueue(recipient="aroa17@unal.edu.co"), enqueue(recipient="Equipo@unal.edu.co")
    sender = FailingSender()
    worker = dispatcher(sender, recipients=RecipientPolicy(allowed=frozenset({"equipo@unal.edu.co"})))

    worker.dispatch_pending()

    assert [email.recipient for email in sender.sent] == ["Equipo@unal.edu.co"]
    assert sender.keys == [f"outbox-{inside}"]
    row = _outbox(conn, outside)
    assert (row["status"], row["attempts"], row["sent_at"]) == ("skipped", 0, None)


def test_phase9_an_empty_list_lets_nothing_out(enqueue, dispatcher, conn):
    email_id = enqueue()
    sender = FailingSender()

    dispatcher(sender, recipients=RecipientPolicy()).dispatch_pending()

    assert sender.keys == []
    assert _outbox(conn, email_id)["status"] == "skipped"


def test_hu36_a_notice_is_not_sent_without_a_valid_authorization(enqueue, dispatcher, conn):
    notice, about_application = enqueue(purpose="notices"), enqueue(purpose="application")
    sender = ConsoleSender()

    dispatcher(sender, notices_allowed=lambda email: False).dispatch_pending()

    assert _outbox(conn, notice)["status"] == "cancelled"
    assert _outbox(conn, about_application)["status"] == "sent", "application emails need no notices consent"


# Pace and privacy ------------------------------------------------------------------------------


def test_phase9_sends_at_most_two_emails_per_second(enqueue, dispatcher):
    for _ in range(3):
        enqueue()
    slept, ticks = [], iter([0.0, 0.1, 0.1, 0.2, 0.2, 5.0, 5.0])
    worker = dispatcher(ConsoleSender(), min_interval=0.5, sleep=slept.append, monotonic=lambda: next(ticks))

    worker.dispatch_pending()

    assert slept == pytest.approx([0.4, 0.4])


def test_phase9_logs_never_carry_the_address_or_the_content(enqueue, dispatcher, caplog):
    caplog.set_level("INFO")
    enqueue(recipient="ana.perez@unal.edu.co")
    enqueue(recipient="ana.perez@unal.edu.co", purpose="notices")
    sender = FailingSender(TemporaryDeliveryError("500 application_error"))

    dispatcher(sender, notices_allowed=lambda email: False).dispatch_pending()

    assert "Outbox" in caplog.text
    for personal in ("ana.perez", "unal.edu.co", "Hola", "equipo"):
        assert personal not in caplog.text


def test_cancel_pending_only_touches_matching_pending_emails(notifications, conn):
    def add(**payload):
        return notifications.enqueue(recipient="a@unal.edu.co", template="greeting", payload=payload)

    match, other = add(application_id="1", who="x"), add(application_id="2", who="x")

    assert notifications.cancel_pending(template="greeting", match={"application_id": "1"}) == 1
    assert _outbox(conn, match)["status"] == "cancelled"
    assert _outbox(conn, other)["status"] == "pending"
