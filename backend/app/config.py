"""Runtime configuration, read from environment variables documented in .env.example."""

from __future__ import annotations

import os
from collections.abc import Mapping
from dataclasses import dataclass, field

_TRUE = {"1", "true", "yes", "on"}
_FALSE = {"0", "false", "no", "off"}

EMAIL_BACKENDS = ("smtp", "resend", "console")
RECIPIENT_MODES = ("allowlist", "confirmed", "all")

# The accounts of seeds/demo.py: the only ones that POST /auth/dev-login accepts by default.
DEMO_ACCOUNTS = frozenset(
    {
        "estudiante.demo@unal.edu.co",
        "director.demo@unal.edu.co",
        "director2.demo@unal.edu.co",
        "vicedecanatura.demo@unal.edu.co",
    }
)
ANY_ACCOUNT = "*"


class ConfigError(RuntimeError):
    """A required environment variable is missing or has an invalid value."""


@dataclass(frozen=True)
class Config:
    database_url: str
    secret_key: str | None = field(default=None, repr=False)
    session_cookie_secure: bool = True
    # Public address of the frontend: Google's return URL and the links in emails start here.
    public_base_url: str = "http://localhost:5173"
    dev_login_enabled: bool = False
    # Who may sign in without Google when dev_login_enabled. "*" (local only) accepts any address.
    dev_login_emails: frozenset[str] = DEMO_ACCOUNTS
    # Swagger UI at /api/v1/docs and the OpenAPI document at /api/v1/openapi.yaml.
    api_docs_enabled: bool = False
    # Show the user's Google profile photo to that user only. Add it to the privacy notice before
    # turning it on outside local development.
    profile_picture_enabled: bool = False
    allowed_email_domain: str = "unal.edu.co"
    vice_dean_emails: frozenset[str] = frozenset()
    google_client_id: str | None = None
    google_client_secret: str | None = field(default=None, repr=False)
    # Email, used by the worker only. The allowlist is the default: with an empty list nothing is sent.
    email_backend: str = "smtp"
    email_from: str | None = None
    email_recipient_mode: str = "allowlist"
    email_allowed_recipients: frozenset[str] = frozenset()
    resend_api_key: str | None = field(default=None, repr=False)
    smtp_host: str | None = None
    smtp_port: int = 587
    smtp_user: str | None = None
    smtp_password: str | None = field(default=None, repr=False)
    smtp_from: str | None = None
    # HU-22: days without an answer before the student gets the reminder.
    application_reminder_days: int = 5
    db_pool_min_size: int = 1
    db_pool_max_size: int = 5
    db_pool_timeout: float = 10.0
    worker_poll_seconds: float = 15.0
    log_level: str = "INFO"

    @classmethod
    def from_env(cls, env: Mapping[str, str] | None = None) -> Config:
        env = os.environ if env is None else env
        database_url = _text(env, "DATABASE_URL")
        if database_url is None:
            raise ConfigError("DATABASE_URL is required")
        return cls(
            database_url=database_url,
            secret_key=_text(env, "SECRET_KEY"),
            session_cookie_secure=_bool(env, "SESSION_COOKIE_SECURE", True),
            public_base_url=(_text(env, "PUBLIC_BASE_URL") or "http://localhost:5173").rstrip("/"),
            dev_login_enabled=_bool(env, "DEV_LOGIN_ENABLED", False),
            dev_login_emails=_email_set(_text(env, "DEV_LOGIN_EMAILS")) or DEMO_ACCOUNTS,
            api_docs_enabled=_bool(env, "API_DOCS_ENABLED", False),
            profile_picture_enabled=_bool(env, "PROFILE_PICTURE_ENABLED", False),
            allowed_email_domain=(_text(env, "ALLOWED_EMAIL_DOMAIN") or "unal.edu.co").lower(),
            vice_dean_emails=_email_set(_text(env, "VICE_DEAN_EMAILS")),
            google_client_id=_text(env, "GOOGLE_CLIENT_ID"),
            google_client_secret=_text(env, "GOOGLE_CLIENT_SECRET"),
            email_backend=_choice(env, "EMAIL_BACKEND", EMAIL_BACKENDS, "smtp"),
            email_from=_text(env, "EMAIL_FROM"),
            email_recipient_mode=_choice(env, "EMAIL_RECIPIENT_MODE", RECIPIENT_MODES, "allowlist"),
            email_allowed_recipients=_email_set(_text(env, "EMAIL_ALLOWED_RECIPIENTS")),
            resend_api_key=_text(env, "RESEND_API_KEY"),
            smtp_host=_text(env, "SMTP_HOST"),
            smtp_port=_int(env, "SMTP_PORT", 587),
            smtp_user=_text(env, "SMTP_USER"),
            smtp_password=_text(env, "SMTP_PASSWORD"),
            smtp_from=_text(env, "SMTP_FROM"),
            application_reminder_days=_positive(env, "APPLICATION_REMINDER_DAYS", 5),
            db_pool_min_size=_int(env, "DB_POOL_MIN_SIZE", 1),
            db_pool_max_size=_int(env, "DB_POOL_MAX_SIZE", 5),
            db_pool_timeout=_float(env, "DB_POOL_TIMEOUT", 10.0),
            worker_poll_seconds=_float(env, "WORKER_POLL_SECONDS", 15.0),
            log_level=(_text(env, "LOG_LEVEL") or "INFO").upper(),
        )


def _text(env: Mapping[str, str], name: str) -> str | None:
    value = env.get(name, "").strip()
    return value or None


def _bool(env: Mapping[str, str], name: str, default: bool) -> bool:
    value = _text(env, name)
    if value is None:
        return default
    if value.lower() in _TRUE:
        return True
    if value.lower() in _FALSE:
        return False
    raise ConfigError(f"{name} must be true or false")


def _choice(env: Mapping[str, str], name: str, options: tuple[str, ...], default: str) -> str:
    value = (_text(env, name) or default).lower()
    if value not in options:
        raise ConfigError(f"{name} must be one of: {', '.join(options)}")
    return value


def _int(env: Mapping[str, str], name: str, default: int) -> int:
    value = _text(env, name)
    if value is None:
        return default
    try:
        return int(value)
    except ValueError:
        raise ConfigError(f"{name} must be an integer") from None


def _positive(env: Mapping[str, str], name: str, default: int) -> int:
    value = _int(env, name, default)
    if value < 1:
        raise ConfigError(f"{name} must be at least 1")
    return value


def _float(env: Mapping[str, str], name: str, default: float) -> float:
    value = _text(env, name)
    if value is None:
        return default
    try:
        return float(value)
    except ValueError:
        raise ConfigError(f"{name} must be a number") from None


def _email_set(value: str | None) -> frozenset[str]:
    if value is None:
        return frozenset()
    return frozenset(email.strip().lower() for email in value.split(",") if email.strip())
