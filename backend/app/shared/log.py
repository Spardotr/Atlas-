"""Logging helpers. Logs must never contain names or email addresses."""

from __future__ import annotations

import logging
import traceback

_FORMAT = "%(asctime)s %(levelname)s [%(name)s] %(message)s"


def configure_logging(level: str = "INFO") -> None:
    root = logging.getLogger()
    if not root.handlers:
        logging.basicConfig(level=level, format=_FORMAT)
    else:
        root.setLevel(level)


def log_exception(logger: logging.Logger, context: str, error: BaseException) -> None:
    """Log the exception type and stack frames, but not its message.

    Exception messages can carry personal data; PostgreSQL unique-violation details, for example,
    include the duplicated email. Frames show code locations only, never variable values.
    """
    frames = "".join(traceback.format_tb(error.__traceback__))
    logger.error("%s: %s\n%s", context, type(error).__name__, frames.rstrip())
