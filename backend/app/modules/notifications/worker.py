"""Outbox worker: python -m app.modules.notifications.worker

Runs as its own process (the `worker` service in docker-compose and Railway) and sends the emails
that the other modules wrote to outbox_email.
"""

from __future__ import annotations

import logging
import signal
import sys
import threading

from app.config import Config, ConfigError
from app.modules.notifications.senders import SmtpEmailSender
from app.modules.notifications.service import OutboxDispatcher
from app.modules.notifications.templates import TEMPLATES
from app.shared.db import Database, PooledDatabase
from app.shared.log import configure_logging, log_exception

logger = logging.getLogger(__name__)


def build_dispatcher(config: Config, db: Database) -> OutboxDispatcher:
    if not config.smtp_host or not config.smtp_from:
        raise ConfigError("SMTP_HOST and SMTP_FROM are required to run the notifications worker")
    sender = SmtpEmailSender(
        host=config.smtp_host,
        port=config.smtp_port,
        from_address=config.smtp_from,
        username=config.smtp_user,
        password=config.smtp_password,
    )
    return OutboxDispatcher(db, sender, TEMPLATES)


def run(dispatcher: OutboxDispatcher, stop: threading.Event, poll_seconds: float) -> None:
    while not stop.is_set():
        try:
            processed = dispatcher.dispatch_pending()
        except Exception as error:  # keep the worker alive, e.g. while the database restarts
            log_exception(logger, "Outbox dispatch failed; retrying", error)
            processed = 0
        if processed == 0:
            stop.wait(poll_seconds)


def main() -> int:
    config = Config.from_env()
    configure_logging(config.log_level)
    db = PooledDatabase(config.database_url, min_size=1, max_size=2, timeout=config.db_pool_timeout)
    try:
        dispatcher = build_dispatcher(config, db)
        stop = threading.Event()
        for signum in (signal.SIGTERM, signal.SIGINT):
            signal.signal(signum, lambda *_: stop.set())
        logger.info("Notifications worker started (polling every %.0f s)", config.worker_poll_seconds)
        run(dispatcher, stop, config.worker_poll_seconds)
        logger.info("Notifications worker stopped")
    finally:
        db.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
