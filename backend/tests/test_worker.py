"""Phase 9: how the worker is put together from the environment's variables."""

import threading
from dataclasses import replace

import pytest

from app.config import ConfigError
from app.container import build_container
from app.modules.notifications.senders.console import ConsoleSender
from app.modules.notifications.senders.resend import ResendSender
from app.modules.notifications.senders.smtp import SmtpEmailSender
from app.modules.notifications.worker import (
    PeriodicTask,
    build_dispatcher,
    build_recipient_policy,
    build_sender,
    run,
    run_due_tasks,
)
from tests.factories import insert_consent, insert_seedbed, insert_user, make_student, sign_in


def test_phase9_the_backend_is_chosen_by_configuration(config):
    resend = replace(config, email_backend="resend", resend_api_key="re_x", email_from="Atlas <onboarding@resend.dev>")

    assert isinstance(build_sender(resend), ResendSender)
    assert isinstance(build_sender(replace(config, email_backend="console")), ConsoleSender)
    assert isinstance(build_sender(replace(config, smtp_host="mailpit", smtp_from="a@x.org")), SmtpEmailSender)


@pytest.mark.parametrize(
    ("values", "missing"),
    [
        ({"email_backend": "resend", "email_from": "a@x.org"}, "RESEND_API_KEY"),
        ({"email_backend": "resend", "resend_api_key": "re_x"}, "EMAIL_FROM"),
        ({"email_backend": "smtp"}, "SMTP_HOST"),
    ],
)
def test_phase9_the_worker_does_not_start_half_configured(config, values, missing):
    with pytest.raises(ConfigError, match=missing):
        build_sender(replace(config, **values))


@pytest.fixture
def policy_for(config, db, clock):
    def _build(**values):
        changed = replace(config, **values)
        return build_recipient_policy(changed, build_container(changed, db, clock))

    return _build


def test_phase9_resend_reaches_nobody_by_default(policy_for):
    policy = policy_for(email_backend="resend")

    assert not policy.allows("aroa17@unal.edu.co")


def test_phase9_resend_reaches_the_list_or_everyone_when_configured(policy_for):
    listed = policy_for(email_backend="resend", email_allowed_recipients=frozenset({"equipo@unal.edu.co"}))
    everyone = policy_for(email_backend="resend", email_recipient_mode="all")

    assert listed.allows("equipo@unal.edu.co")
    assert not listed.allows("aroa17@unal.edu.co")
    assert everyone.allows("aroa17@unal.edu.co")


def test_phase9_mailpit_captures_everything_but_a_real_smtp_server_obeys_the_list(policy_for):
    mailpit = {"smtp_host": "mailpit", "smtp_from": "a@x.org"}

    assert policy_for(**mailpit).allows("director.demo@unal.edu.co")
    assert not policy_for(**mailpit, smtp_user="atlas").allows("director.demo@unal.edu.co")


def test_phase9_confirmed_mode_reaches_whoever_signed_in_with_google_and_nobody_else(policy_for, conn, clock):
    policy = policy_for(
        email_backend="resend",
        email_recipient_mode="confirmed",
        email_allowed_recipients=frozenset({"equipo@unal.edu.co"}),
    )
    insert_user(conn, email="ana.perez@unal.edu.co", email_confirmed_at=clock.now())
    insert_user(conn, email="inventada@unal.edu.co")  # demo data, or signed in without Google
    insert_seedbed(conn, director_email="aroa17@unal.edu.co")

    assert policy.allows("ana.perez@unal.edu.co") and policy.allows("Ana.Perez@unal.edu.co")
    assert policy.allows("equipo@unal.edu.co"), "the list still counts"
    for address in ("inventada@unal.edu.co", "aroa17@unal.edu.co", "nadie@unal.edu.co", "ana.perez@gmail.com"):
        assert not policy.allows(address)


def test_phase9_a_deleted_profile_is_no_longer_a_confirmed_recipient(policy_for, app, conn, clock):
    policy = policy_for(email_backend="resend", email_recipient_mode="confirmed")
    student = make_student(conn, email="ana.perez@unal.edu.co", email_confirmed_at=clock.now())

    sign_in(app.test_client(), student["id"]).delete("/api/v1/me")

    assert not policy.allows("ana.perez@unal.edu.co")


def test_hu36_the_worker_asks_for_the_current_notices_consent(config, db, clock, conn):
    services = build_container(config, db, clock)
    student = make_student(conn, email="ana.perez@unal.edu.co")
    allowed = build_dispatcher(replace(config, email_backend="console"), services)._notices_allowed

    assert not allowed("ana.perez@unal.edu.co"), "without the authorization"
    consent = insert_consent(conn, student["id"], purpose="notices")
    assert allowed("ana.perez@unal.edu.co")
    conn.execute("UPDATE consent SET revoked_at = now() WHERE id = %s", (consent,))
    assert not allowed("ana.perez@unal.edu.co"), "after revoking it"
    assert not allowed("nadie@unal.edu.co")


def test_tasks_run_at_start_and_then_once_per_period():
    runs = []
    task = PeriodicTask("reminders", lambda: runs.append(1), every_seconds=3600)

    for now in (0.0, 15.0, 3599.0, 3600.0):
        run_due_tasks([task], now)

    assert len(runs) == 2


def test_a_failing_task_does_not_stop_the_worker(caplog):
    personal = "ana.perez@unal.edu.co"

    def fail():
        raise RuntimeError(personal)

    run_due_tasks([PeriodicTask("reminders", fail)], 0.0)

    assert "Task reminders failed" in caplog.text
    assert personal not in caplog.text


def test_the_worker_keeps_going_when_the_database_fails():
    stop = threading.Event()

    class Dispatcher:
        calls = 0

        def dispatch_pending(self):
            self.calls += 1
            if self.calls == 1:
                raise ConnectionError("database restarting")
            stop.set()
            return 0

    dispatcher = Dispatcher()
    run(dispatcher, stop, poll_seconds=0.0)

    assert dispatcher.calls == 2
