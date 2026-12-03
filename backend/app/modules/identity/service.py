"""Identity rules: who may sign in (HU-08), which role they get (HU-09) and their profile data."""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from datetime import datetime
from typing import Any
from uuid import UUID

from app.modules.catalog.service import CatalogService
from app.modules.identity import repository
from app.modules.identity.providers import VerifiedIdentity
from app.shared.auth import DIRECTOR, STUDENT, VICE_DEAN, Actor, require_role
from app.shared.clock import Clock
from app.shared.db import Database
from app.shared.errors import Conflict, PermissionDenied, ValidationFailed
from app.shared.validation import required_int, required_text

PROGRAMS = (
    "Ingeniería Agrícola",
    "Ingeniería Civil",
    "Ingeniería de Sistemas y Computación",
    "Ingeniería Eléctrica",
    "Ingeniería Electrónica",
    "Ingeniería Industrial",
    "Ingeniería Mecánica",
    "Ingeniería Mecatrónica",
    "Ingeniería Química",
)
MAX_SEMESTER = 10  # the form offers 1 to 9 and "10 o más"
PROFILE_FIELDS = ("full_name", "program", "semester")

DOMAIN_REJECTED = "Solo puedes entrar con tu correo @unal.edu.co"
ADULT_DECLARATION_REQUIRED = "Primero declara que eres mayor de edad."


class IdentityService:
    def __init__(
        self,
        db: Database,
        clock: Clock,
        catalog: CatalogService,
        *,
        allowed_domain: str,
        vice_dean_emails: frozenset[str],
    ) -> None:
        self._db = db
        self._clock = clock
        self._catalog = catalog
        self._domain = allowed_domain.lower()
        self._vice_dean_emails = vice_dean_emails

    # Sign-in -----------------------------------------------------------------------------------

    def sign_in(self, identity: VerifiedIdentity, *, confirms_email: bool) -> Actor:
        """Create the profile on first sign-in (keyed by the institutional email) and refresh the role.

        `confirms_email` is true only when the provider proved that the person owns the address, which
        lets them receive email in environments that write to confirmed people only.
        """
        email = identity.email.strip().lower()
        if not (
            identity.email_verified
            and (identity.hosted_domain or "").lower() == self._domain
            and email.endswith("@" + self._domain)
        ):
            raise PermissionDenied(DOMAIN_REJECTED, code="domain_not_allowed")
        role = self._resolve_role(email)
        with self._db.transaction() as conn:
            row = repository.find_active_by_email(conn, email)
            if row is None:
                name = (identity.full_name or "").strip()[:120] or None
                row = repository.insert(conn, email=email, full_name=name, role=role, created_at=self._clock.now())
            else:
                repository.set_role(conn, row["id"], role)
            if confirms_email:
                repository.confirm_email(conn, row["id"], at=self._clock.now())
            if role == DIRECTOR:
                self._catalog.link_director(email, row["id"])
        actor = self.get_actor(row["id"])
        assert actor is not None
        return actor

    def _resolve_role(self, email: str) -> str:
        if email in self._vice_dean_emails:
            return VICE_DEAN
        if self._catalog.directed_by_email(email):
            return DIRECTOR
        return STUDENT

    # Reads -------------------------------------------------------------------------------------

    def get_actor(self, user_id: UUID) -> Actor | None:
        with self._db.connection() as conn:
            row = repository.find_active(conn, user_id)
        if row is None:
            return None
        return Actor(
            id=row["id"],
            email=row["email"],
            full_name=row["full_name"],
            role=row["role"],
            adult_declared_at=row["adult_declared_at"],
        )

    def describe(self, actor: Actor) -> dict[str, Any]:
        """GET /me: profile, role and, for directors, their seedbeds (HU-09)."""
        profile = self.profile(actor.id)
        seedbeds = self._catalog.directed_by_email(actor.email) if actor.role == DIRECTOR else []
        return {**profile, "seedbeds": [{"id": s["id"], "name": s["name"]} for s in seedbeds]}

    def profile(self, user_id: UUID) -> dict[str, Any]:
        with self._db.connection() as conn:
            row = repository.find_active(conn, user_id)
        return {
            "id": row["id"],
            "email": row["email"],
            "full_name": row["full_name"],
            "program": row["program"],
            "semester": row["semester"],
            "role": row["role"],
            "adult_declared_at": row["adult_declared_at"],
            "created_at": row["created_at"],
        }

    def profiles(self, user_ids: Iterable[UUID]) -> dict[UUID, dict[str, Any]]:
        """Form data of applicants for directors (HU-19). Deleted profiles come back empty."""
        with self._db.connection() as conn:
            rows = repository.find_many(conn, set(user_ids))
        return {
            row["id"]: {
                "full_name": row["full_name"],
                "program": row["program"],
                "semester": row["semester"],
                "deleted": row["deleted_at"] is not None,
            }
            for row in rows
        }

    def is_email_confirmed(self, email: str) -> bool:
        with self._db.connection() as conn:
            return repository.is_confirmed(conn, email.lower())

    def user_id_at(self, email: str) -> UUID | None:
        with self._db.connection() as conn:
            return repository.id_of_active_email(conn, email)

    def contact_email(self, user_id: UUID) -> str | None:
        with self._db.connection() as conn:
            row = repository.find_active(conn, user_id)
        return row["email"] if row else None

    # Students ----------------------------------------------------------------------------------

    def declare_adult(self, actor: Actor) -> datetime:
        """HU-15: recorded with date and time; declaring again keeps the first date."""
        require_role(actor, STUDENT, message="Solo los estudiantes declaran la mayoría de edad.")
        with self._db.transaction() as conn:
            return repository.declare_adult(conn, actor.id, at=self._clock.now())

    def require_adult(self, actor: Actor) -> None:
        if self.get_actor(actor.id).adult_declared_at is None:
            raise Conflict(ADULT_DECLARATION_REQUIRED, code="adult_declaration_required")

    def update_profile(self, actor: Actor, payload: Mapping[str, Any], *, partial: bool) -> dict[str, Any]:
        """Assign name, program and semester. Without the adult declaration nothing is saved (HU-15)."""
        require_role(actor, STUDENT, message="Solo los estudiantes tienen perfil de postulación.")
        if "email" in payload:
            raise ValidationFailed("El correo institucional no se puede modificar.", code="read_only", field="email")
        values = self.validate_profile(payload, partial=partial)
        self.require_adult(actor)
        with self._db.transaction() as conn:
            repository.update_profile(conn, actor.id, values)
        return self.profile(actor.id)

    def anonymize(self, user_id: UUID) -> None:
        with self._db.transaction() as conn:
            repository.anonymize(conn, user_id, at=self._clock.now())

    @staticmethod
    def validate_profile(payload: Mapping[str, Any], *, partial: bool) -> dict[str, Any]:
        """Name, program and semester, checked in the order the form shows them."""
        values: dict[str, Any] = {}
        if not partial or "full_name" in payload:
            values["full_name"] = required_text(payload, "full_name", max_length=120, message="Escribe tu nombre completo.")
        if not partial or "program" in payload:
            program = payload.get("program")
            if program not in PROGRAMS:
                raise ValidationFailed("Selecciona tu programa curricular.", code="required", field="program")
            values["program"] = program
        if not partial or "semester" in payload:
            values["semester"] = required_int(
                payload, "semester", minimum=1, maximum=MAX_SEMESTER, message="Selecciona tu semestre."
            )
        return values
