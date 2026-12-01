import pytest

from app.modules.notifications.service import MAX_ATTEMPTS, NotificationService, OutboxDispatcher
from app.modules.notifications.templates import EmailMessage
from tests.factories import insert_row

TEMPLATES = {
    "greeting": lambda payload: EmailMessage(subject="Saludo", text_body=f"Hola, {payload['who']}"),
}


class RecordingSender:
    def __init__(self, fail=False):
        self.fail = fail
        self.sent = []

    def send(self, recipient, message):
        if self.fail:
            raise ConnectionRefusedError("smtp is down")
        self.sent.append((recipient, message))


def _outbox(conn, email_id):
    return conn.execute(
        "SELECT status, attempts, last_error, sent_at, next_attempt_at > now() AS deferred "
        "FROM outbox_email WHERE id = %s",
        (email_id,),
    ).fetchone()


def test_enqueue_writes_the_email_to_the_outbox(db, conn):
    email_id = NotificationService(db, TEMPLATES).enqueue(
        recipient="director@unal.edu.co", template="greeting", payload={"who": "equipo"}
    )

    row = conn.execute("SELECT recipient, template, payload, status FROM outbox_email WHERE id = %s", (email_id,))
    assert row.fetchone() == {
        "recipient": "director@unal.edu.co",
        "template": "greeting",
        "payload": {"who": "equipo"},
        "status": "pending",
    }


def test_enqueue_rolls_back_with_the_callers_transaction(db, conn):
    service = NotificationService(db, TEMPLATES)

    with pytest.raises(RuntimeError), db.transaction():
        service.enqueue(recipient="director@unal.edu.co", template="greeting", payload={"who": "x"})
        raise RuntimeError("the caller's operation fails")

    assert conn.execute("SELECT count(*) AS n FROM outbox_email").fetchone()["n"] == 0


def test_enqueue_rejects_unknown_templates(db):
    with pytest.raises(ValueError, match="Unknown email template"):
        NotificationService(db, TEMPLATES).enqueue(recipient="a@unal.edu.co", template="nope", payload={})


def test_dispatch_sends_due_emails_and_marks_them_sent(db, conn):
    email_id = NotificationService(db, TEMPLATES).enqueue(
        recipient="director@unal.edu.co", template="greeting", payload={"who": "equipo"}
    )
    sender = RecordingSender()
    dispatcher = OutboxDispatcher(db, sender, TEMPLATES)

    assert dispatcher.dispatch_pending() == 1
    assert sender.sent == [("director@unal.edu.co", EmailMessage(subject="Saludo", text_body="Hola, equipo"))]
    row = _outbox(conn, email_id)
    assert (row["status"], row["attempts"], row["last_error"]) == ("sent", 1, None)
    assert row["sent_at"] is not None
    assert dispatcher.dispatch_pending() == 0


def test_dispatch_retries_later_when_delivery_fails(db, conn):
    email_id = NotificationService(db, TEMPLATES).enqueue(
        recipient="director@unal.edu.co", template="greeting", payload={"who": "equipo"}
    )
    dispatcher = OutboxDispatcher(db, RecordingSender(fail=True), TEMPLATES)

    assert dispatcher.dispatch_pending() == 1
    row = _outbox(conn, email_id)
    assert (row["status"], row["attempts"], row["last_error"], row["deferred"]) == (
        "pending",
        1,
        "ConnectionRefusedError",
        True,
    )
    assert dispatcher.dispatch_pending() == 0, "a deferred email waits for its next attempt"


def test_dispatch_gives_up_after_the_last_attempt(db, conn):
    email_id = insert_row(
        conn,
        "outbox_email",
        {"recipient": "a@unal.edu.co", "template": "greeting", "payload": '{"who": "x"}', "attempts": MAX_ATTEMPTS - 1},
    )

    OutboxDispatcher(db, RecordingSender(fail=True), TEMPLATES).dispatch_pending()

    row = _outbox(conn, email_id)
    assert (row["status"], row["attempts"]) == ("failed", MAX_ATTEMPTS)


def test_dispatch_marks_unknown_templates_as_failed(db, conn):
    email_id = insert_row(conn, "outbox_email", {"recipient": "a@unal.edu.co", "template": "removed"})
    sender = RecordingSender()

    OutboxDispatcher(db, sender, TEMPLATES).dispatch_pending()

    assert sender.sent == []
    row = _outbox(conn, email_id)
    assert (row["status"], row["last_error"]) == ("failed", "unknown_template")
