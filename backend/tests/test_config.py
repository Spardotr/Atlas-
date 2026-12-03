from dataclasses import replace

import pytest
from flask import session

from app import create_app
from app.config import DEMO_ACCOUNTS, Config, ConfigError


def test_config_requires_database_url():
    with pytest.raises(ConfigError, match="DATABASE_URL"):
        Config.from_env({})


def test_config_reads_environment_variables():
    config = Config.from_env(
        {
            "DATABASE_URL": "postgresql://atlas@db/atlas",
            "SECRET_KEY": "secret",
            "SESSION_COOKIE_SECURE": "false",
            "ALLOWED_EMAIL_DOMAIN": "UNAL.edu.co",
            "VICE_DEAN_EMAILS": " Vicedecanatura@UNAL.edu.co, otra@unal.edu.co ,",
            "SMTP_PORT": "1025",
            "SMTP_USER": "",
        }
    )
    assert config.database_url == "postgresql://atlas@db/atlas"
    assert config.secret_key == "secret"
    assert config.session_cookie_secure is False
    assert config.allowed_email_domain == "unal.edu.co"
    assert config.vice_dean_emails == frozenset({"vicedecanatura@unal.edu.co", "otra@unal.edu.co"})
    assert config.smtp_port == 1025
    assert config.smtp_user is None


def test_config_session_cookie_is_secure_by_default():
    assert Config.from_env({"DATABASE_URL": "postgresql://x"}).session_cookie_secure is True


@pytest.mark.parametrize(
    ("name", "value"),
    [
        ("SESSION_COOKIE_SECURE", "quizás"),
        ("SMTP_PORT", "smtp"),
        ("DB_POOL_TIMEOUT", "rápido"),
        ("EMAIL_BACKEND", "paloma"),
        ("EMAIL_RECIPIENT_MODE", "everyone"),
        ("APPLICATION_REMINDER_DAYS", "0"),
        ("APPLICATION_REMINDER_DAYS", "pronto"),
    ],
)
def test_config_rejects_invalid_values(name, value):
    with pytest.raises(ConfigError, match=name):
        Config.from_env({"DATABASE_URL": "postgresql://x", name: value})


def test_create_app_requires_secret_key(config, db):
    with pytest.raises(ConfigError, match="SECRET_KEY"):
        create_app(replace(config, secret_key=None), database=db)


def test_session_cookie_is_httponly_secure_and_samesite_lax(config, db):
    app = create_app(replace(config, session_cookie_secure=True), database=db)

    @app.get("/api/v1/_test/session")
    def start_session():
        session["probe"] = True
        return {}

    cookie = app.test_client().get("/api/v1/_test/session").headers["Set-Cookie"]
    assert cookie.startswith("atlas_session=")
    assert "HttpOnly" in cookie
    assert "Secure" in cookie
    assert "SameSite=Lax" in cookie


def test_email_goes_to_nobody_unless_configured():
    config = Config.from_env({"DATABASE_URL": "postgresql://x"})

    assert config.email_recipient_mode == "allowlist"
    assert config.email_allowed_recipients == frozenset()


def test_config_never_prints_secrets():
    config = Config.from_env(
        {
            "DATABASE_URL": "postgresql://x",
            "SECRET_KEY": "s3cr3t-session",
            "RESEND_API_KEY": "s3cr3t-resend",
            "SMTP_PASSWORD": "s3cr3t-smtp",
            "GOOGLE_CLIENT_SECRET": "s3cr3t-google",
        }
    )

    assert config.resend_api_key == "s3cr3t-resend"
    assert "s3cr3t" not in repr(config)


@pytest.mark.parametrize(
    ("value", "expected"),
    [(None, DEMO_ACCOUNTS), ("", DEMO_ACCOUNTS), ("*", {"*"}), (" Ana@unal.edu.co ,", {"ana@unal.edu.co"})],
)
def test_dev_login_is_for_the_demo_accounts_unless_configured(value, expected):
    env = {"DATABASE_URL": "postgresql://x"} | ({} if value is None else {"DEV_LOGIN_EMAILS": value})

    assert Config.from_env(env).dev_login_emails == expected


def test_the_demo_accounts_are_the_ones_the_seeds_describe():
    from seeds import demo

    assert all(account in demo.__doc__ for account in DEMO_ACCOUNTS)
