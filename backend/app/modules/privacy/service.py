"""Consents (TH-02, HU-16) and the data subject's rights (HU-33 to HU-36)."""

from __future__ import annotations

from collections.abc import Mapping
from typing import TYPE_CHECKING, Any
from uuid import UUID

from psycopg import errors

from app.modules.identity.service import IdentityService
from app.modules.notifications.service import NotificationService
from app.modules.privacy import repository
from app.shared import audit
from app.shared.auth import STUDENT, Actor, require_role
from app.shared.clock import Clock
from app.shared.db import Database
from app.shared.errors import Conflict, NotFound, PermissionDenied, ValidationFailed
from app.shared.validation import reject_unknown

if TYPE_CHECKING:  # both depend on ConsentService; import for annotations only
    from app.modules.applications.service import ApplicationService
    from app.modules.calls.service import CallService

NOTICE_VERSION = "v1.0"
APPLICATION = "application"
NOTICES = "notices"
PURPOSES = (APPLICATION, NOTICES)


def _consent_view(row: Mapping[str, Any]) -> dict[str, Any]:
    return {
        "id": row["id"],
        "purpose": row["purpose"],
        "notice_version": row["notice_version"],
        "granted_at": row["granted_at"],
        "revoked_at": row["revoked_at"],
        "status": "revoked" if row["revoked_at"] else "valid",
    }


class ConsentService:
    def __init__(self, db: Database, clock: Clock, identity: IdentityService) -> None:
        self._db = db
        self._clock = clock
        self._identity = identity

    def grant(self, actor: Actor, payload: Mapping[str, Any]) -> tuple[dict[str, Any], bool]:
        """HU-16: record the authorization before the form is shown. Returns (consent, created)."""
        require_role(actor, STUDENT, message="Solo los estudiantes otorgan autorizaciones.")
        reject_unknown(payload, ("purpose", "notice_version"))
        purpose = payload.get("purpose")
        if purpose not in PURPOSES:
            raise ValidationFailed("Indica la finalidad de la autorización.", code="invalid_purpose", field="purpose")
        if payload.get("notice_version") != NOTICE_VERSION:
            raise ValidationFailed(
                f"Acepta la versión vigente del aviso de privacidad ({NOTICE_VERSION}).",
                code="outdated_notice",
                field="notice_version",
            )
        self._identity.require_adult(actor)
        with self._db.transaction() as conn:
            current = repository.valid(conn, actor.id, purpose, lock=True)
            if current is not None:
                return _consent_view(current), False
            try:
                with conn.transaction():
                    row = repository.insert(
                        conn, user_id=actor.id, purpose=purpose, notice_version=NOTICE_VERSION, granted_at=self._clock.now()
                    )
            except errors.UniqueViolation:  # granted concurrently: return that one
                return _consent_view(repository.valid(conn, actor.id, purpose)), False
        return _consent_view(row), True

    def valid_consent(self, user_id: UUID, purpose: str, *, lock: bool = False) -> dict[str, Any] | None:
        """lock=True keeps a concurrent revocation waiting until the caller's transaction ends."""
        with self._db.transaction() as conn:
            row = repository.valid(conn, user_id, purpose, lock=lock)
        return _consent_view(row) if row else None

    def accepts_notices(self, user_id: UUID) -> bool:
        """HU-36: notice emails go only to users with a valid 'notices' consent."""
        return self.valid_consent(user_id, NOTICES) is not None

    def accepts_notices_at(self, email: str) -> bool:
        """The same, from the address of an email about to be sent (the worker asks)."""
        user_id = self._identity.user_id_at(email)
        return user_id is not None and self.accepts_notices(user_id)

    def history(self, user_id: UUID) -> list[dict[str, Any]]:
        """TH-02: every authorization and revocation with date, time, notice version and purpose."""
        with self._db.connection() as conn:
            return [_consent_view(row) for row in repository.history(conn, user_id)]

    def revoke(self, actor: Actor, consent_id: UUID) -> dict[str, Any]:
        """Fill revoked_at. Side effects (withdrawals) belong to DataRightsService.revoke."""
        with self._db.transaction() as conn:
            row = repository.get(conn, consent_id, lock=True)
            if row is None:
                raise NotFound("No encontramos esta autorización.")
            if row["user_id"] != actor.id:
                raise PermissionDenied("Solo puedes revocar tus propias autorizaciones.")
            if row["revoked_at"] is not None:
                raise Conflict("Esta autorización ya fue revocada.", code="already_revoked")
            repository.revoke(conn, consent_id, at=self._clock.now())
            return _consent_view(repository.get(conn, consent_id))

    def revoke_all(self, user_id: UUID) -> int:
        with self._db.transaction() as conn:
            return repository.revoke_all(conn, user_id, at=self._clock.now())


class DataRightsService:
    def __init__(
        self,
        db: Database,
        clock: Clock,
        *,
        identity: IdentityService,
        consents: ConsentService,
        calls: CallService,
        applications: ApplicationService,
        notifications: NotificationService,
    ) -> None:
        self._db = db
        self._clock = clock
        self._identity = identity
        self._consents = consents
        self._calls = calls
        self._applications = applications
        self._notifications = notifications

    def my_data(self, actor: Actor) -> dict[str, Any]:
        """HU-33: personal data, applications, active alerts and every authorization."""
        require_role(actor, STUDENT, message="Esta sección es para estudiantes.")
        return {
            "profile": self._identity.profile(actor.id),
            "consents": self._consents.history(actor.id),
            "applications": self._applications.list_for_student(actor),
            "call_alerts": self._calls.alerts_of(actor),
        }

    def correct(self, actor: Actor, payload: Mapping[str, Any]) -> dict[str, Any]:
        """HU-34: name, program and semester. Open applications read them from the profile."""
        require_role(actor, STUDENT, message="Esta sección es para estudiantes.")
        reject_unknown(payload, ("full_name", "program", "semester", "email"))
        self._identity.update_profile(actor, payload, partial=True)
        return self.my_data(actor)

    def revoke(self, actor: Actor, consent_id: UUID) -> dict[str, Any]:
        """HU-36: revoking 'application' withdraws open applications; revoking 'notices' stops notices
        and cancels the alerts."""
        require_role(actor, STUDENT, message="Esta sección es para estudiantes.")
        with self._db.transaction() as conn:
            consent = self._consents.revoke(actor, consent_id)
            withdrawn = 0
            if consent["purpose"] == APPLICATION:
                withdrawn = self._applications.withdraw_open_for_student(actor.id)
            else:
                self._calls.cancel_alerts_of(actor.id)
            audit.record(
                conn,
                actor_id=actor.id,
                action="consent_revoked",
                entity="consent",
                entity_id=consent_id,
                occurred_at=self._clock.now(),
                detail={"purpose": consent["purpose"], "withdrawn_applications": withdrawn},
            )
        return {"consent": consent, "withdrawn_applications": withdrawn}

    def delete_profile(self, actor: Actor) -> dict[str, Any]:
        """HU-35: withdraw open applications, erase answers and contact data, keep consents as legal record."""
        require_role(actor, STUDENT, message="Esta sección es para estudiantes.")
        with self._db.transaction() as conn:
            withdrawn = self._applications.withdraw_open_for_student(actor.id)
            self._applications.erase_answers_of_student(actor.id)
            self._calls.delete_alerts_of(actor.id)
            self._consents.revoke_all(actor.id)
            self._notifications.forget_recipient(actor.email)
            self._identity.anonymize(actor.id)
            audit.record(
                conn,
                actor_id=actor.id,
                action="profile_deleted",
                entity="app_user",
                entity_id=actor.id,
                occurred_at=self._clock.now(),
                detail={"withdrawn_applications": withdrawn},
            )
        return {"withdrawn_applications": withdrawn}
