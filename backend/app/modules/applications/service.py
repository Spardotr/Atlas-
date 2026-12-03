"""Application rules (HU-17, HU-18, HU-19, HU-21, HU-23) and the record of who read them (TH-04)."""

from __future__ import annotations

from collections.abc import Mapping
from datetime import datetime, timedelta
from typing import Any
from uuid import UUID

from psycopg import errors

from app.modules.applications import repository
from app.modules.calls.service import CallService
from app.modules.catalog.service import CatalogService
from app.modules.identity.service import IdentityService
from app.modules.notifications.service import NotificationService
from app.modules.privacy.service import APPLICATION, ConsentService
from app.shared import audit
from app.shared.auth import STUDENT, Actor, require_role
from app.shared.clock import BOGOTA, Clock
from app.shared.db import Database
from app.shared.errors import Conflict, NotFound, ValidationFailed
from app.shared.validation import optional_text, reject_unknown

AVAILABILITY_OPTIONS = ("Menos de 5 h por semana", "Entre 5 y 10 h por semana", "Más de 10 h por semana")
# The whole form. There is no field for sensitive data (HU-17).
FORM_FIELDS = ("full_name", "program", "semester", "availability", "motivation")
MAX_MOTIVATION = 500
DECISIONS = ("accepted", "rejected")
ACTIVE_APPLICATION_INDEX = "application_one_active_per_call"  # migration 002

SUBMITTED_MESSAGE = "Postulación enviada"
REMINDER_TEMPLATE = "application_pending"
CONSENT_REQUIRED = "Acepta la autorización de tratamiento de datos antes de postularte."


class ApplicationService:
    def __init__(
        self,
        db: Database,
        clock: Clock,
        *,
        calls: CallService,
        catalog: CatalogService,
        identity: IdentityService,
        consents: ConsentService,
        notifications: NotificationService,
        public_base_url: str,
        reminder_days: int,
    ) -> None:
        self._db = db
        self._clock = clock
        self._calls = calls
        self._catalog = catalog
        self._identity = identity
        self._consents = consents
        self._notifications = notifications
        self._base_url = public_base_url.rstrip("/")
        self._reminder_after = timedelta(days=reminder_days)

    # Students ----------------------------------------------------------------------------------

    def submit(self, actor: Actor, call_id: UUID, payload: Mapping[str, Any]) -> dict[str, Any]:
        """HU-17: open call, valid consent and no other active application, all in one transaction."""
        require_role(actor, STUDENT, message="Solo los estudiantes pueden postularse.")
        reject_unknown(payload, FORM_FIELDS)
        self._identity.validate_profile(payload, partial=False)
        availability = payload.get("availability")
        if availability not in AVAILABILITY_OPTIONS:
            raise ValidationFailed("Selecciona tu disponibilidad semanal.", code="required", field="availability")
        motivation = optional_text(payload, "motivation", max_length=MAX_MOTIVATION)
        self._identity.require_adult(actor)

        now = self._clock.now()
        with self._db.transaction() as conn:
            call = self._calls.lock_open_call(call_id)
            consent = self._consents.valid_consent(actor.id, APPLICATION, lock=True)
            if consent is None:  # TH-02: without a valid consent nothing reaches the director
                raise Conflict(CONSENT_REQUIRED, code="consent_required")
            if repository.has_active(conn, call_id, actor.id):
                raise Conflict("Ya tienes una postulación activa en esta convocatoria.", code="already_applied")
            self._identity.update_profile(actor, payload, partial=False)
            try:
                with conn.transaction():
                    row = repository.insert(
                        conn,
                        number=repository.next_number(conn, now.astimezone(BOGOTA).year),
                        call_id=call_id,
                        student_id=actor.id,
                        consent_id=consent["id"],
                        availability=availability,
                        motivation=motivation,
                        submitted_at=now,
                    )
            except errors.UniqueViolation as error:
                if error.diag.constraint_name != ACTIVE_APPLICATION_INDEX:
                    raise
                raise Conflict("Ya tienes una postulación activa en esta convocatoria.", code="already_applied") from None
            seedbed = self._catalog.notification_target(call["seedbed_id"])
            # HU-18: the director gets the link only; the student's data stays in Atlas.
            self._notifications.enqueue(
                recipient=seedbed["director_email"],
                template="new_application",
                payload={"seedbed_name": seedbed["name"], "link": f"{self._base_url}/director/postulaciones/{row['id']}"},
            )
        return {
            "message": SUBMITTED_MESSAGE,
            "id": row["id"],
            "number": row["number"],
            "status": row["status"],
            "submitted_at": row["submitted_at"],
            "call_id": call_id,
            "seedbed": {"id": call["seedbed_id"], "name": seedbed["name"]},
        }

    def list_for_student(self, actor: Actor) -> list[dict[str, Any]]:
        """HU-21: the student sees the same result that was emailed."""
        require_role(actor, STUDENT, message="Esta sección es para estudiantes.")
        with self._db.connection() as conn:
            rows = repository.for_student(conn, actor.id)
        calls = self._calls.get_many(row["call_id"] for row in rows)
        names = self._catalog.names(call["seedbed_id"] for call in calls.values())
        return [
            {
                "id": row["id"],
                "number": row["number"],
                "status": row["status"],
                "submitted_at": row["submitted_at"],
                "decided_at": row["decided_at"],
                "status_changed_at": row["status_changed_at"],
                "availability": row["availability"],
                "motivation": row["motivation"],
                "term": calls[row["call_id"]]["term"],
                "seedbed": {
                    "id": calls[row["call_id"]]["seedbed_id"],
                    "name": names.get(calls[row["call_id"]]["seedbed_id"]),
                },
            }
            for row in rows
        ]

    # Directors ---------------------------------------------------------------------------------

    def list_for_seedbed(self, actor: Actor, seedbed_id: UUID) -> list[dict[str, Any]]:
        """HU-19: the director's inbox, in order of arrival. TH-04: who listed which, in the same transaction."""
        self._catalog.require_owner(actor, seedbed_id)
        with self._db.transaction() as conn:
            calls = {call["id"]: call for call in self._calls.for_seedbed(seedbed_id)}
            rows = repository.for_calls(conn, calls)
            profiles = self._identity.profiles(row["student_id"] for row in rows)
            audit.record(
                conn,
                actor_id=actor.id,
                action="application.listed",
                entity="seedbed",
                entity_id=seedbed_id,
                occurred_at=self._clock.now(),
                detail={"application_ids": [str(row["id"]) for row in rows]},
            )
        return [self._director_view(row, profiles.get(row["student_id"]), calls[row["call_id"]]) for row in rows]

    def get_for_director(self, actor: Actor, application_id: UUID) -> dict[str, Any]:
        """HU-19. TH-04: without its record there is no access, so both share the transaction."""
        with self._db.transaction() as conn:
            row, call = self._owned(conn, actor, application_id)
            view = self._view_for_director(row, call)
            audit.record(
                conn,
                actor_id=actor.id,
                action="application.viewed",
                entity="application",
                entity_id=application_id,
                occurred_at=self._clock.now(),
            )
        return view

    def start_review(self, actor: Actor, application_id: UUID) -> dict[str, Any]:
        """HU-23: opening the detail moves a submitted application to review. It returns no form
        data: the only ways to read it are the ones TH-04 records."""
        now = self._clock.now()
        with self._db.transaction() as conn:
            self._owned(conn, actor, application_id, lock=True)
            if repository.start_review(conn, application_id, at=now):
                audit.record(
                    conn,
                    actor_id=actor.id,
                    action="application_in_review",
                    entity="application",
                    entity_id=application_id,
                    occurred_at=now,
                )
            row = repository.get(conn, application_id)
        return {"id": row["id"], "status": row["status"], "status_changed_at": row["status_changed_at"]}

    def decide(self, actor: Actor, application_id: UUID, payload: Mapping[str, Any]) -> dict[str, Any]:
        """HU-19, HU-21: only the director decides; the decision is audited and emailed to the student."""
        reject_unknown(payload, ("decision",))
        decision = payload.get("decision")
        if decision not in DECISIONS:
            raise ValidationFailed("Indica si aceptas o rechazas la postulación.", code="invalid_decision", field="decision")
        now = self._clock.now()
        with self._db.transaction() as conn:
            row = repository.get(conn, application_id, lock=True)
            if row is None:
                raise NotFound("No encontramos esta postulación.")
            call = self._calls.lock_for_decision(row["call_id"])
            self._catalog.require_owner(actor, call["seedbed_id"])
            if row["status"] not in repository.OPEN_STATUSES:
                raise Conflict("Esta postulación ya tiene una decisión o fue retirada.", code="not_pending")
            if decision == "accepted":
                accepted = repository.accepted_counts(conn, [call["id"]]).get(call["id"], 0)
                if accepted >= call["seats"]:
                    raise Conflict("No hay cupos disponibles: aumenta los cupos antes de aceptar.", code="no_seats")
            repository.decide(conn, application_id, status=decision, decided_by=actor.id, at=now)
            self._cancel_reminder(application_id)
            audit.record(
                conn,
                actor_id=actor.id,
                action="application_decided",
                entity="application",
                entity_id=application_id,
                occurred_at=now,
                detail={"decision": decision},
            )
            student_email = self._identity.contact_email(row["student_id"])
            if student_email is not None:
                seedbed = self._catalog.notification_target(call["seedbed_id"])
                self._notifications.enqueue(
                    recipient=student_email,
                    template="application_decided",
                    payload={
                        "seedbed_name": seedbed["name"],
                        "number": row["number"],
                        "decision": decision,
                        "link": f"{self._base_url}/mi-cuenta?tab=postulaciones",
                    },
                )
            # application_decided already records this access (TH-04).
            return self._view_for_director(repository.get(conn, application_id), call)

    # Used by other modules ---------------------------------------------------------------------

    def accepted_counts(self, call_ids: list[UUID]) -> dict[UUID, int]:
        with self._db.connection() as conn:
            return repository.accepted_counts(conn, call_ids)

    def withdraw_open_for_student(self, student_id: UUID) -> int:
        with self._db.transaction() as conn:
            withdrawn = repository.withdraw_open_for_student(conn, student_id, at=self._clock.now())
            for application_id in withdrawn:
                self._cancel_reminder(application_id)
        return len(withdrawn)

    def enqueue_pending_reminders(self, now: datetime) -> int:
        """HU-22: tell the student that an application is still under review. One reminder per
        application, queued and marked in the same transaction. The worker calls it every hour."""
        count = 0
        while self._enqueue_reminder(now):
            count += 1
        return count

    def _enqueue_reminder(self, now: datetime) -> bool:
        with self._db.transaction() as conn:
            row = repository.claim_reminder(conn, submitted_before=now - self._reminder_after, at=now)
            if row is None:
                return False
            recipient = self._identity.contact_email(row["student_id"])
            if recipient is not None:
                call = self._calls.get(row["call_id"])
                self._notifications.enqueue(
                    recipient=recipient,
                    template=REMINDER_TEMPLATE,
                    payload={
                        "application_id": str(row["id"]),
                        "seedbed_name": self._catalog.notification_target(call["seedbed_id"])["name"],
                        "number": row["number"],
                        "link": f"{self._base_url}/mi-cuenta?tab=postulaciones",
                    },
                )
        return True

    def _cancel_reminder(self, application_id: UUID) -> None:
        """An answered or withdrawn application no longer needs the reminder that is still queued."""
        self._notifications.cancel_pending(template=REMINDER_TEMPLATE, match={"application_id": str(application_id)})

    def erase_answers_of_student(self, student_id: UUID) -> None:
        with self._db.transaction() as conn:
            repository.erase_answers_of_student(conn, student_id)

    # Helpers -----------------------------------------------------------------------------------

    def _owned(
        self, conn: Any, actor: Actor, application_id: UUID, *, lock: bool = False
    ) -> tuple[dict[str, Any], dict[str, Any]]:
        """The application and its call, if the actor directs the seedbed."""
        row = repository.get(conn, application_id, lock=lock)
        if row is None:
            raise NotFound("No encontramos esta postulación.")
        call = self._calls.get(row["call_id"])
        self._catalog.require_owner(actor, call["seedbed_id"])
        return row, call

    def _view_for_director(self, row: Mapping[str, Any], call: Mapping[str, Any]) -> dict[str, Any]:
        profile = self._identity.profiles([row["student_id"]]).get(row["student_id"])
        return self._director_view(row, profile, call)

    @staticmethod
    def _director_view(row: Mapping[str, Any], profile: Mapping[str, Any] | None, call: Mapping[str, Any]) -> dict[str, Any]:
        """HU-19: only the form data; nothing once the application is withdrawn or the profile deleted."""
        hidden = row["status"] == "withdrawn" or profile is None or profile["deleted"]
        return {
            "id": row["id"],
            "number": row["number"],
            "status": row["status"],
            "submitted_at": row["submitted_at"],
            "decided_at": row["decided_at"],
            "status_changed_at": row["status_changed_at"],
            "call_id": row["call_id"],
            "term": call["term"],
            "form": None
            if hidden
            else {
                "full_name": profile["full_name"],
                "program": profile["program"],
                "semester": profile["semester"],
                "availability": row["availability"],
                "motivation": row["motivation"],
            },
        }
