"""Dependency wiring: every service is built once, in dependency order, and shared by the routes.

Dependencies only point one way: catalog ← identity ← consents ← calls ← applications ← data rights.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from flask import current_app

from app.config import Config
from app.modules.applications.service import ApplicationService
from app.modules.calls.service import CallService
from app.modules.catalog.service import CatalogService
from app.modules.identity.providers import IdentityProvider
from app.modules.identity.service import IdentityService
from app.modules.imports.service import ImportService
from app.modules.metrics.service import MetricsService
from app.modules.notifications.service import NotificationService
from app.modules.notifications.templates import TEMPLATES
from app.modules.privacy.service import ConsentService, DataRightsService
from app.shared.clock import Clock
from app.shared.db import Database


@dataclass
class Container:
    config: Config
    db: Database
    clock: Clock
    notifications: NotificationService
    catalog: CatalogService
    identity: IdentityService
    calls: CallService
    consents: ConsentService
    applications: ApplicationService
    rights: DataRightsService
    metrics: MetricsService
    imports: ImportService
    identity_provider: IdentityProvider | None = field(default=None)


def build_container(config: Config, db: Database, clock: Clock) -> Container:
    notifications = NotificationService(db, clock, TEMPLATES)
    catalog = CatalogService(db, clock)
    identity = IdentityService(
        db,
        clock,
        catalog,
        allowed_domain=config.allowed_email_domain,
        vice_dean_emails=config.vice_dean_emails,
    )
    consents = ConsentService(db, clock, identity)
    calls = CallService(
        db,
        clock,
        catalog=catalog,
        identity=identity,
        consents=consents,
        notifications=notifications,
        public_base_url=config.public_base_url,
    )
    applications = ApplicationService(
        db,
        clock,
        calls=calls,
        catalog=catalog,
        identity=identity,
        consents=consents,
        notifications=notifications,
        public_base_url=config.public_base_url,
        reminder_days=config.application_reminder_days,
    )
    rights = DataRightsService(
        db,
        clock,
        identity=identity,
        consents=consents,
        calls=calls,
        applications=applications,
        notifications=notifications,
    )
    return Container(
        config=config,
        db=db,
        clock=clock,
        notifications=notifications,
        catalog=catalog,
        identity=identity,
        calls=calls,
        consents=consents,
        applications=applications,
        rights=rights,
        metrics=MetricsService(db, clock),
        imports=ImportService(db, catalog),
    )


def container() -> Container:
    return current_app.extensions["atlas"]
