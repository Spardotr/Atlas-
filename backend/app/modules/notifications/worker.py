"""Outbox worker: python -m app.modules.notifications.worker

Runs as its own process (the `worker` service in docker-compose and Railway) and sends the emails
that the other modules wrote to outbox_email. It also runs the hourly tasks, so no scheduler is
needed. It is the only process that has the provider's API key.
"""

from __future__ import annotations

import logging
import signal
import sys
import threading
import time
from collections.abc import Callable, Sequence
from dataclasses import dataclass

from app.config import Config, ConfigError
from app.container import Container, build_container
from app.modules.notifications.senders import EmailSender
from app.modules.notifications.senders.console import ConsoleSender
from app.modules.notifications.senders.resend import ResendSender
from app.modules.notifications.senders.smtp import SmtpEmailSender
from app.modules.notifications.service import OutboxDispatcher, RecipientPolicy
from app.modules.notifications.templates import TEMPLATES
from app.shared.clock import SystemClock
from app.shared.db import PooledDatabase
from app.shared.log import configure_logging, log_exception

logger = logging.getLogger(__name__)

# Resend allows 10 requests per second per team, shared by every environment.
RESEND_MIN_INTERVAL = 0.5


@dataclass
class PeriodicTask:
    name: str
    action: Callable[[], object]
    every_seconds: float = 3600.0
    next_run: float = 0.0


def build_sender(config: Config) -> EmailSender:
    if config.email_backend == "resend":
        if not config.resend_api_key or not config.email_from:
            raise ConfigError("RESEND_API_KEY and EMAIL_FROM are required with EMAIL_BACKEND=resend")
        return ResendSender(api_key=config.resend_api_key, from_address=config.email_from)
    if config.email_backend == "console":
        return ConsoleSender()
    if not config.smtp_host or not config.smtp_from:
        raise ConfigError("SMTP_HOST and SMTP_FROM are required with EMAIL_BACKEND=smtp")
    return SmtpEmailSender(
        host=config.smtp_host,
        port=config.smtp_port,
        from_address=config.smtp_from,
        username=config.smtp_user,
        password=config.smtp_password,
    )


def build_recipient_policy(config: Config, services: Container) -> RecipientPolicy:
    # Mailpit captures everything and takes no credentials. Any other server may reach real people,
    # so it obeys EMAIL_RECIPIENT_MODE like Resend does.
    if config.email_backend == "smtp" and not config.smtp_user:
        return RecipientPolicy(allow_all=True)
    return RecipientPolicy(
        allow_all=config.email_recipient_mode == "all",
        allowed=config.email_allowed_recipients,
        is_confirmed=services.identity.is_email_confirmed if config.email_recipient_mode == "confirmed" else None,
    )


def build_dispatcher(config: Config, services: Container) -> OutboxDispatcher:
    policy = build_recipient_policy(config, services)
    if config.email_recipient_mode == "allowlist" and not policy.allow_all and not policy.allowed:
        logger.warning("EMAIL_ALLOWED_RECIPIENTS is empty: every email will be skipped")
    return OutboxDispatcher(
        services.db,
        services.clock,
        build_sender(config),
        TEMPLATES,
        recipients=policy,
        notices_allowed=services.consents.accepts_notices_at,
        min_interval=RESEND_MIN_INTERVAL if config.email_backend == "resend" else 0.0,
    )


def build_tasks(services: Container) -> list[PeriodicTask]:
    return [
        PeriodicTask(
            "application reminders (HU-22)",
            lambda: services.applications.enqueue_pending_reminders(services.clock.now()),
        ),
    ]


def run(
    dispatcher: OutboxDispatcher,
    stop: threading.Event,
    poll_seconds: float,
    tasks: Sequence[PeriodicTask] = (),
    monotonic: Callable[[], float] = time.monotonic,
) -> None:
    while not stop.is_set():
        run_due_tasks(tasks, monotonic())
        try:
            processed = dispatcher.dispatch_pending()
        except Exception as error:  # keep the worker alive, e.g. while the database restarts
            log_exception(logger, "Outbox dispatch failed; retrying", error)
            processed = 0
        if processed == 0:
            stop.wait(poll_seconds)


def run_due_tasks(tasks: Sequence[PeriodicTask], now: float) -> None:
    for task in tasks:
        if now < task.next_run:
            continue
        task.next_run = now + task.every_seconds
        try:
            task.action()
        except Exception as error:
            log_exception(logger, f"Task {task.name} failed; it runs again later", error)


def main() -> int:
    config = Config.from_env()
    configure_logging(config.log_level)
    logging.getLogger("httpx").setLevel(logging.WARNING)
    db = PooledDatabase(config.database_url, min_size=1, max_size=2, timeout=config.db_pool_timeout)
    try:
        services = build_container(config, db, SystemClock())
        dispatcher = build_dispatcher(config, services)
        stop = threading.Event()
        for signum in (signal.SIGTERM, signal.SIGINT):
            signal.signal(signum, lambda *_: stop.set())
        logger.info(
            "Notifications worker started (%s, recipients: %s, polling every %.0f s)",
            config.email_backend,
            config.email_recipient_mode if config.email_backend != "smtp" else "Mailpit",
            config.worker_poll_seconds,
        )
        run(dispatcher, stop, config.worker_poll_seconds, build_tasks(services))
        logger.info("Notifications worker stopped")
    finally:
        db.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
