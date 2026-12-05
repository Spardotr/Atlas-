"""Call rules (HU-32, HU-12): one open call per seedbed, automatic closing, early closing. Alerts of
the next opening (HU-13, HU-14)."""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from datetime import timedelta
from typing import Any
from uuid import UUID

from psycopg import errors

from app.modules.calls import repository
from app.modules.catalog.service import CatalogService
from app.modules.identity.service import IdentityService
from app.modules.notifications.service import NOTICES as NOTICES_EMAIL
from app.modules.notifications.service import NotificationService
from app.modules.privacy.service import NOTICES, ConsentService
from app.shared.auth import STUDENT, Actor, require_role
from app.shared.clock import Clock, bogota_today, term_of
from app.shared.db import Database
from app.shared.errors import Conflict, NotFound, ValidationFailed
from app.shared.validation import reject_unknown, required_date, required_int

MAX_SEATS = 200
NO_OPEN_CALL = "Este semillero no tiene convocatoria abierta."
CALL_IS_OPEN = "La convocatoria de este semillero ya está abierta: puedes postularte."
NOTICES_REQUIRED = "Acepta la autorización de avisos por correo para pedir este aviso."
ONLY_STUDENTS = "Solo los estudiantes piden avisos de convocatorias."


class CallService:
    def __init__(
        self,
        db: Database,
        clock: Clock,
        *,
        catalog: CatalogService,
        identity: IdentityService,
        consents: ConsentService,
        notifications: NotificationService,
        public_base_url: str,
    ) -> None:
        self._db = db
        self._clock = clock
        self._catalog = catalog
        self._identity = identity
        self._consents = consents
        self._notifications = notifications
        self._base_url = public_base_url.rstrip("/")

    # Reads -------------------------------------------------------------------------------------

    def current_calls(self, seedbed_ids: Iterable[UUID]) -> dict[UUID, dict[str, Any]]:
        """Latest call of each seedbed with its effective status."""
        with self._db.connection() as conn:
            rows = repository.latest_for_seedbeds(conn, seedbed_ids, now=self._clock.now())
        return {row["seedbed_id"]: self._view(row) for row in rows}

    def get(self, call_id: UUID) -> dict[str, Any]:
        with self._db.connection() as conn:
            row = repository.get(conn, call_id, now=self._clock.now())
        if row is None:
            raise NotFound("No encontramos esta convocatoria.")
        return self._view(row)

    def get_many(self, call_ids: Iterable[UUID]) -> dict[UUID, dict[str, Any]]:
        with self._db.connection() as conn:
            return {row["id"]: self._view(row) for row in repository.get_many(conn, set(call_ids), now=self._clock.now())}

    def for_seedbed(self, seedbed_id: UUID) -> list[dict[str, Any]]:
        with self._db.connection() as conn:
            return [self._view(row) for row in repository.for_seedbed(conn, seedbed_id, now=self._clock.now())]

    # Used by the applications module, inside its transaction -----------------------------------

    def lock_open_call(self, call_id: UUID) -> dict[str, Any]:
        """The call, locked against concurrent closing; 409 unless it is effectively open."""
        with self._db.transaction() as conn:
            row = repository.get(conn, call_id, now=self._clock.now(), lock="FOR SHARE")
        if row is None:
            raise NotFound("No encontramos esta convocatoria.")
        if not row["is_open"]:
            raise Conflict(NO_OPEN_CALL, code="call_closed")
        return self._view(row)

    def lock_for_decision(self, call_id: UUID) -> dict[str, Any]:
        """The call, locked so that concurrent acceptances count seats one at a time."""
        with self._db.transaction() as conn:
            row = repository.get(conn, call_id, now=self._clock.now(), lock="FOR UPDATE")
        if row is None:
            raise NotFound("No encontramos esta convocatoria.")
        return self._view(row)

    # Director actions --------------------------------------------------------------------------

    def open(self, actor: Actor, seedbed_id: UUID, payload: Mapping[str, Any]) -> dict[str, Any]:
        record = self._catalog.require_owner(actor, seedbed_id)
        if record["kind"] != "seedbed":
            raise Conflict(
                "Los grupos de investigación no abren convocatorias: las abren sus semilleros.",
                code="research_group_has_no_calls",
            )
        reject_unknown(payload, ("closes_on", "seats", "term"))
        closes_on = self._closing_date(payload)
        seats = required_int(payload, "seats", minimum=1, maximum=MAX_SEATS, message=f"Indica entre 1 y {MAX_SEATS} cupos.")
        term = payload.get("term") or term_of(bogota_today(self._clock))
        if not isinstance(term, str) or len(term) != 6 or term[4] != "-" or term[5] not in "12" or not term[:4].isdigit():
            raise ValidationFailed("Usa el formato de periodo AAAA-1 o AAAA-2.", code="invalid_term", field="term")
        now = self._clock.now()
        with self._db.transaction() as conn:
            repository.lock_alerts(conn, seedbed_id)
            current = repository.find_open_row(conn, seedbed_id, now=now)
            if current is not None:
                if current["is_open"]:
                    raise Conflict("Ya hay una convocatoria abierta para este semillero.", code="call_already_open")
                # Expired by date but still marked open: record the automatic closing first.
                repository.close(conn, current["id"], closed_at=current["closes_at"])
            try:
                with conn.transaction():
                    call_id = repository.insert(
                        conn, seedbed_id=seedbed_id, term=term, closes_on=closes_on, seats=seats, opened_at=now
                    )
            except errors.UniqueViolation:
                raise Conflict("Ya hay una convocatoria abierta para este semillero.", code="call_already_open") from None
            call = self.get(call_id)
            self._notify_opening(conn, call)
        return call

    def update(self, actor: Actor, call_id: UUID, payload: Mapping[str, Any]) -> dict[str, Any]:
        """Close early (status = 'closed') or change the closing date and seats. Values are assigned."""
        reject_unknown(payload, ("closes_on", "seats", "status"))
        current = self.get(call_id)
        self._catalog.require_owner(actor, current["seedbed_id"])
        values: dict[str, Any] = {}
        if "closes_on" in payload:
            values["closes_on"] = self._closing_date(payload)
        if "seats" in payload:
            values["seats"] = required_int(payload, "seats", minimum=1, maximum=MAX_SEATS, message=f"Indica entre 1 y {MAX_SEATS} cupos.")
        status = payload.get("status")
        if status not in (None, "open", "closed"):
            raise ValidationFailed("El estado solo puede ser open o closed.", code="invalid_status", field="status")
        with self._db.transaction() as conn:
            repository.lock_alerts(conn, current["seedbed_id"])
            row = repository.get(conn, call_id, now=self._clock.now(), lock="FOR UPDATE")
            if row["status"] == "closed":
                if status == "closed" and not values:
                    return self._view(row)  # closing twice is a no-op
                raise Conflict("Esta convocatoria ya está cerrada. Abre una nueva.", code="call_closed")
            repository.update(conn, call_id, values)
            if status == "closed":
                repository.close(conn, call_id, closed_at=self._clock.now())
            call = self.get(call_id)
            if not row["is_open"] and call["status"] == "open":
                # It had closed by itself, and a later closing date opens it again.
                self._notify_opening(conn, call)
        return call

    # Alerts (HU-13, HU-14) ---------------------------------------------------------------------

    def alerts_of(self, actor: Actor) -> list[dict[str, Any]]:
        require_role(actor, STUDENT, message=ONLY_STUDENTS)
        with self._db.connection() as conn:
            rows = repository.active_alerts(conn, actor.id)
        names = self._catalog.names(row["seedbed_id"] for row in rows)
        return [self._alert_view(row, names) for row in rows]

    def ask_alert(self, actor: Actor, seedbed_id: UUID) -> tuple[dict[str, Any], bool]:
        """Returns (alert, created). Asking again keeps the one it already has."""
        require_role(actor, STUDENT, message=ONLY_STUDENTS)
        names = self._catalog.names([seedbed_id])
        if seedbed_id not in names:
            raise NotFound("No encontramos este semillero.")
        self._identity.require_adult(actor)
        with self._db.transaction() as conn:
            repository.lock_alerts(conn, seedbed_id)
            consent = self._consents.valid_consent(actor.id, NOTICES, lock=True)
            if consent is None:
                raise Conflict(NOTICES_REQUIRED, code="notices_consent_required")
            current = self.current_calls([seedbed_id]).get(seedbed_id)
            if current is not None and current["status"] == "open":
                raise Conflict(CALL_IS_OPEN, code="call_open")
            row = repository.find_alert(conn, actor.id, seedbed_id)
            if row is not None:
                return self._alert_view(row, names), False
            row = repository.insert_alert(
                conn, user_id=actor.id, seedbed_id=seedbed_id, consent_id=consent["id"], at=self._clock.now()
            )
        return self._alert_view(row, names), True

    def cancel_alert(self, actor: Actor, seedbed_id: UUID) -> None:
        require_role(actor, STUDENT, message=ONLY_STUDENTS)
        with self._db.transaction() as conn:
            repository.cancel_alerts(conn, actor.id, at=self._clock.now(), seedbed_id=seedbed_id)

    def cancel_alerts_of(self, user_id: UUID) -> int:
        """HU-36: without the notices authorization there are no alerts."""
        with self._db.transaction() as conn:
            return repository.cancel_alerts(conn, user_id, at=self._clock.now())

    def delete_alerts_of(self, user_id: UUID) -> int:
        """HU-35."""
        with self._db.transaction() as conn:
            return repository.delete_alerts(conn, user_id)

    def _notify_opening(self, conn: Any, call: Mapping[str, Any]) -> None:
        """HU-14: one email per active alert, queued in the transaction that opens the call. The alert
        is spent: closing and opening again repeats nothing."""
        user_ids = repository.spend_alerts(conn, call["seedbed_id"], at=self._clock.now())
        if not user_ids:
            return
        name = self._catalog.names([call["seedbed_id"]])[call["seedbed_id"]]
        for user_id in user_ids:
            recipient = self._identity.contact_email(user_id)
            if recipient is None:
                continue
            self._notifications.enqueue(
                recipient=recipient,
                template="call_opened",
                purpose=NOTICES_EMAIL,
                payload={
                    "seedbed_name": name,
                    "closes_on": call["closes_on"].strftime("%d/%m/%Y"),
                    "seats": call["seats"],
                    "link": f"{self._base_url}/semilleros/{call['seedbed_id']}",
                    "revoke_link": f"{self._base_url}/mi-cuenta?tab=autorizaciones",
                },
            )

    @staticmethod
    def _alert_view(row: Mapping[str, Any], names: Mapping[UUID, str]) -> dict[str, Any]:
        return {
            "seedbed": {"id": row["seedbed_id"], "name": names.get(row["seedbed_id"])},
            "created_at": row["created_at"],
        }

    # Helpers -----------------------------------------------------------------------------------

    def _closing_date(self, payload: Mapping[str, Any]):
        closes_on = required_date(payload, "closes_on", message="Indica la fecha de cierre.")
        today = bogota_today(self._clock)
        if closes_on < today:
            raise ValidationFailed("La fecha de cierre no puede estar en el pasado.", code="past_date", field="closes_on")
        if closes_on > today + timedelta(days=366):
            raise ValidationFailed("La fecha de cierre debe estar dentro del próximo año.", code="too_far", field="closes_on")
        return closes_on

    @staticmethod
    def _view(row: Mapping[str, Any]) -> dict[str, Any]:
        return {
            "id": row["id"],
            "seedbed_id": row["seedbed_id"],
            "term": row["term"],
            "status": "open" if row["is_open"] else "closed",
            "closes_on": row["closes_on"],
            "closes_at": row["closes_at"],
            "seats": row["seats"],
            "opened_at": row["opened_at"],
            "closed_at": row["closed_at"],
        }
