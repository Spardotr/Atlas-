"""Atlas backend: Flask application factory and dependency wiring."""

from __future__ import annotations

import atexit
import logging

from flask import Blueprint, Flask

from app import health
from app.api_docs import routes as api_docs_routes
from app.config import ANY_ACCOUNT, Config, ConfigError
from app.container import build_container
from app.modules.applications import routes as applications_routes
from app.modules.calls import routes as calls_routes
from app.modules.catalog import routes as catalog_routes
from app.modules.identity import routes as identity_routes
from app.modules.identity.providers import IdentityProvider
from app.modules.imports import routes as imports_routes
from app.modules.metrics import routes as metrics_routes
from app.modules.privacy import routes as privacy_routes
from app.shared.clock import Clock, SystemClock
from app.shared.db import Database, PooledDatabase
from app.shared.errors import register_error_handlers
from app.shared.json import AtlasJSONProvider
from app.shared.log import configure_logging

API_PREFIX = "/api/v1"
MAX_REQUEST_BYTES = 5 * 1024 * 1024

logger = logging.getLogger(__name__)


def create_app(
    config: Config | None = None,
    *,
    database: Database | None = None,
    clock: Clock | None = None,
    identity_provider: IdentityProvider | None = None,
) -> Flask:
    config = config if config is not None else Config.from_env()
    if not config.secret_key:
        raise ConfigError("SECRET_KEY is required")
    configure_logging(config.log_level)

    app = Flask(__name__)
    app.json_provider_class = AtlasJSONProvider
    app.json = AtlasJSONProvider(app)
    app.config.update(
        SECRET_KEY=config.secret_key,
        SESSION_COOKIE_NAME="atlas_session",
        SESSION_COOKIE_HTTPONLY=True,
        SESSION_COOKIE_SECURE=config.session_cookie_secure,
        SESSION_COOKIE_SAMESITE="Lax",
        MAX_CONTENT_LENGTH=MAX_REQUEST_BYTES,
    )
    app.url_map.strict_slashes = False

    if database is None:
        database = PooledDatabase(
            config.database_url,
            min_size=config.db_pool_min_size,
            max_size=config.db_pool_max_size,
            timeout=config.db_pool_timeout,
        )
        atexit.register(database.close)
    services = build_container(config, database, clock or SystemClock())
    services.identity_provider = identity_provider or _google_provider(app, config)
    app.extensions["atlas"] = services
    if config.dev_login_enabled:
        logger.warning(
            "DEV_LOGIN_ENABLED is on: anyone can sign in as %s",
            "any institutional email. Local use only" if ANY_ACCOUNT in config.dev_login_emails else "a demo account",
        )

    register_error_handlers(app)

    api = Blueprint("api", __name__, url_prefix=API_PREFIX)
    for module in (
        health,
        identity_routes,
        catalog_routes,
        calls_routes,
        applications_routes,
        privacy_routes,
        metrics_routes,
        imports_routes,
        api_docs_routes,
    ):
        api.register_blueprint(module.bp)
    app.register_blueprint(api)
    return app


def _google_provider(app: Flask, config: Config) -> IdentityProvider | None:
    if not (config.google_client_id and config.google_client_secret):
        return None
    from app.modules.identity.providers.google import GoogleIdentityProvider

    return GoogleIdentityProvider(
        app,
        client_id=config.google_client_id,
        client_secret=config.google_client_secret,
        hosted_domain=config.allowed_email_domain,
    )
