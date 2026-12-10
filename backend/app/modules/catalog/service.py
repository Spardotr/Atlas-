"""Catalog rules: public views, ownership of a record, director edits (HU-29, HU-30) and imports (TH-01)."""

from __future__ import annotations

import re
from collections.abc import Iterable, Mapping
from typing import Any
from uuid import UUID

from app.modules.catalog import repository
from app.shared.auth import DIRECTOR, Actor
from app.shared.clock import Clock
from app.shared.db import Database
from app.shared.errors import NotFound, PermissionDenied, ValidationFailed
from app.shared.validation import optional_bool, optional_text, reject_unknown, required_int

PAGE_SIZE = 20

AREAS = (
    "Inteligencia artificial",
    "Robótica y control",
    "Ingeniería de software",
    "Redes y telecomunicaciones",
    "Energía y sostenibilidad",
    "Bioingeniería",
    "Ciencia de datos",
    "Electrónica",
    "Materiales",
    "Estructuras y construcción",
    "Agroindustria y biosistemas",
    "Ambiente y recursos hídricos",
    "Procesos químicos y bioprocesos",
    "Educación y divulgación científica",
    "Gestión industrial y logística",
)

# What a director may change on their record (HU-30). Name, area and director come from the
# institutional load.
EDITABLE_FIELDS = (
    "presentation",
    "requirements",
    "research_lines",
    "phone",
    "phone_public",
    "whatsapp",
    "whatsapp_public",
)
# Fields a new import must not overwrite once the director edited them (TH-01).
IMPORTED_EDITABLE_FIELDS = ("presentation", "requirements", "research_lines")

PHONE_PATTERN = re.compile(r"^[0-9+()\s-]{7,30}$")
MAX_LINES = 10

# Talks and student works the director publishes on the record (migration 011).
PRODUCT_TYPES = ("talk", "poster", "article", "thesis", "software", "other")
PRODUCT_FIELDS = ("product_type", "title", "venue", "year", "url", "authors", "authors_public")
MAX_PRODUCTS = 100
FIRST_PRODUCT_YEAR = 1950
URL_PATTERN = re.compile(r"^https?://\S+$")

NOT_RECORD_DIRECTOR = (
    "Tu correo no coincide con el del director registrado en esta ficha. Para corregirlo, escribe a la "
    "Vicedecanatura de Investigación de la Facultad de Ingeniería indicando el semillero y tu correo institucional."
)


def _blank(value: Any) -> Any:
    if isinstance(value, str) and not value.strip():
        return None
    return value


class CatalogService:
    def __init__(self, db: Database, clock: Clock) -> None:
        self._db = db
        self._clock = clock

    # Public catalog ----------------------------------------------------------------------------

    def search(
        self, query: str | None, page: int, area: str | None = None, kind: str | None = None
    ) -> dict[str, Any]:
        if area is not None and area not in AREAS:
            raise ValidationFailed("Elige un área temática de la lista.", code="invalid_area", field="area")
        with self._db.connection() as conn:
            rows, total = repository.search(
                conn, query=query, area=area, kind=kind, limit=PAGE_SIZE, offset=(page - 1) * PAGE_SIZE
            )
            lines = repository.lines_for(conn, [row["id"] for row in rows])
        return {
            "items": [self._view(row, lines.get(row["id"], [])) for row in rows],
            "page": page,
            "page_size": PAGE_SIZE,
            "total": total,
        }

    def areas(self) -> list[str]:
        """HU-03: areas with at least one seedbed, so that no link leads to another empty search."""
        with self._db.connection() as conn:
            in_use = repository.areas_in_use(conn)
        return [area for area in AREAS if area in in_use]

    def get(self, seedbed_id: UUID, actor: Actor | None = None) -> dict[str, Any]:
        with self._db.connection() as conn:
            row = repository.get(conn, seedbed_id)
            if row is None:
                raise NotFound("No encontramos este semillero.")
            lines = repository.lines_for(conn, [seedbed_id]).get(seedbed_id, [])
            products = repository.products_for(conn, seedbed_id)
        view = self._view(row, lines)
        owner = actor is not None and self._is_owner(actor, row)
        view["products"] = [self._product_view(product, owner=owner) for product in products]
        if owner:
            view["contact_settings"] = {
                "phone": row["phone"],
                "phone_public": row["phone_public"],
                "whatsapp": row["whatsapp"],
                "whatsapp_public": row["whatsapp_public"],
            }
        return view

    def names(self, seedbed_ids: Iterable[UUID]) -> dict[UUID, str]:
        with self._db.connection() as conn:
            return {row["id"]: row["name"] for row in repository.get_many(conn, set(seedbed_ids))}

    # Directors ---------------------------------------------------------------------------------

    def directed_by_email(self, email: str) -> list[dict[str, Any]]:
        with self._db.connection() as conn:
            return repository.directed_by_email(conn, email)

    def link_director(self, email: str, user_id: UUID) -> None:
        with self._db.transaction() as conn:
            repository.link_director(conn, email, user_id)

    def require_owner(self, actor: Actor, seedbed_id: UUID) -> dict[str, Any]:
        """The record, if the actor directs it. 404 if it does not exist, 403 otherwise (HU-09, HU-30)."""
        with self._db.connection() as conn:
            row = repository.get(conn, seedbed_id)
        if row is None:
            raise NotFound("No encontramos este semillero.")
        if not self._is_owner(actor, row):
            raise PermissionDenied("Solo el director de este semillero puede hacer esta acción.")
        return row

    def notification_target(self, seedbed_id: UUID) -> dict[str, Any]:
        with self._db.connection() as conn:
            row = repository.get(conn, seedbed_id)
        if row is None:
            raise NotFound("No encontramos este semillero.")
        return {"name": row["name"], "director_email": row["director_email"]}

    def verify(self, actor: Actor, seedbed_id: UUID) -> dict[str, Any]:
        """HU-29: the director confirms a preloaded record, which becomes verified."""
        with self._db.transaction() as conn:
            row = repository.get(conn, seedbed_id, for_update=True)
            if row is None:
                raise NotFound("No encontramos este semillero.")
            if row["director_email"] != actor.email:
                raise PermissionDenied(NOT_RECORD_DIRECTOR, code="not_record_director")
            if row["record_status"] != "verified":
                repository.verify(conn, seedbed_id, director_id=actor.id, at=self._clock.now())
        return self.get(seedbed_id, actor)

    def update(self, actor: Actor, seedbed_id: UUID, payload: Mapping[str, Any]) -> dict[str, Any]:
        """HU-30: the director edits the record; changes are public at once."""
        reject_unknown(payload, EDITABLE_FIELDS)
        changes = self._parse_edit(payload)
        with self._db.transaction() as conn:
            row = repository.get(conn, seedbed_id, for_update=True)
            if row is None:
                raise NotFound("No encontramos este semillero.")
            if not self._is_owner(actor, row):
                raise PermissionDenied("Solo el director de este semillero puede editar la ficha.")
            current_lines = repository.lines_for(conn, [seedbed_id]).get(seedbed_id, [])
            values, edited = self._apply_contact_rules(row, changes)
            for field in ("presentation", "requirements"):
                if field in changes and changes[field] != row[field]:
                    values[field] = changes[field]
                    edited.add(field)
            lines = changes.get("research_lines")
            if lines is not None and lines != current_lines:
                repository.replace_lines(conn, seedbed_id, lines)
                edited.add("research_lines")
            if edited:
                values["updated_at"] = self._clock.now()
                values["director_edited_fields"] = sorted(set(row["director_edited_fields"]) | edited)
                repository.update(conn, seedbed_id, values)
        return self.get(seedbed_id, actor)

    # Talks and student works -------------------------------------------------------------------

    def add_product(self, actor: Actor, seedbed_id: UUID, payload: Mapping[str, Any]) -> dict[str, Any]:
        """The director publishes a talk or a student work on their record."""
        reject_unknown(payload, PRODUCT_FIELDS)
        values = self._parse_product(payload)
        for field, message in (
            ("product_type", "Elige el tipo de trabajo."),
            ("title", "Escribe el título."),
            ("year", "Escribe el año."),
        ):
            if values.get(field) is None:
                raise ValidationFailed(message, code="required", field=field)
        values.setdefault("authors_public", False)
        self._check_authors(values)
        now = self._clock.now()
        with self._db.transaction() as conn:
            row = self._owned_record(conn, actor, seedbed_id)
            if repository.count_products(conn, seedbed_id) >= MAX_PRODUCTS:
                raise ValidationFailed(
                    f"Una ficha admite máximo {MAX_PRODUCTS} trabajos.", code="too_many", field="title"
                )
            product_id = repository.insert_product(conn, seedbed_id, {**values, "created_at": now, "updated_at": now})
            repository.update(conn, row["id"], {"updated_at": now})
            product = repository.get_product(conn, product_id)
        return self._product_view(product, owner=True)

    def update_product(self, actor: Actor, product_id: UUID, payload: Mapping[str, Any]) -> dict[str, Any]:
        """Partial edit. New author names need a new authorization, as a new phone does (HU-30)."""
        reject_unknown(payload, PRODUCT_FIELDS)
        changes = self._parse_product(payload)
        for field in ("product_type", "title", "year"):
            if field in payload and changes.get(field) is None:
                raise ValidationFailed("Este campo es obligatorio.", code="required", field=field)
        now = self._clock.now()
        with self._db.transaction() as conn:
            current = repository.get_product(conn, product_id, for_update=True)
            if current is None:
                raise NotFound("No encontramos este trabajo.")
            self._owned_record(conn, actor, current["seedbed_id"])
            values = {field: value for field, value in changes.items() if current[field] != value}
            if "authors" in values and "authors_public" not in payload:
                values["authors_public"] = False
            self._check_authors({**current, **values})
            if values:
                repository.update_product(conn, product_id, {**values, "updated_at": now})
                repository.update(conn, current["seedbed_id"], {"updated_at": now})
            product = repository.get_product(conn, product_id)
        return self._product_view(product, owner=True)

    def delete_product(self, actor: Actor, product_id: UUID) -> None:
        with self._db.transaction() as conn:
            current = repository.get_product(conn, product_id, for_update=True)
            if current is None:
                raise NotFound("No encontramos este trabajo.")
            self._owned_record(conn, actor, current["seedbed_id"])
            repository.delete_product(conn, product_id)
            repository.update(conn, current["seedbed_id"], {"updated_at": self._clock.now()})

    def _owned_record(self, conn: Any, actor: Actor, seedbed_id: UUID) -> dict[str, Any]:
        row = repository.get(conn, seedbed_id, for_update=True)
        if row is None:
            raise NotFound("No encontramos este semillero.")
        if not self._is_owner(actor, row):
            raise PermissionDenied("Solo el director de este semillero puede publicar sus trabajos.")
        return row

    def _parse_product(self, payload: Mapping[str, Any]) -> dict[str, Any]:
        values: dict[str, Any] = {}
        if "product_type" in payload:
            kind = payload["product_type"]
            if kind is not None and kind not in PRODUCT_TYPES:
                raise ValidationFailed("Elige un tipo de trabajo de la lista.", code="invalid_type", field="product_type")
            values["product_type"] = kind
        if "title" in payload:
            values["title"] = optional_text(payload, "title", max_length=300)
        if "venue" in payload:
            values["venue"] = optional_text(payload, "venue", max_length=200)
        if "year" in payload:
            year = payload["year"]
            if year == "":
                year = None
            if year is not None:
                last = self._clock.now().year + 1
                year = required_int(
                    payload, "year", minimum=FIRST_PRODUCT_YEAR, maximum=last,
                    message=f"Escribe un año entre {FIRST_PRODUCT_YEAR} y {last}.",
                )
            values["year"] = year
        if "url" in payload:
            url = optional_text(payload, "url", max_length=500)
            if url is not None and not URL_PATTERN.match(url):
                raise ValidationFailed(
                    "Escribe un enlace completo, que empiece por https://", code="invalid_url", field="url"
                )
            values["url"] = url
        if "authors" in payload:
            values["authors"] = optional_text(payload, "authors", max_length=500)
        if "authors_public" in payload:
            values["authors_public"] = bool(optional_bool(payload, "authors_public"))
        return values

    @staticmethod
    def _check_authors(values: Mapping[str, Any]) -> None:
        if values.get("authors_public") and not values.get("authors"):
            raise ValidationFailed(
                "Escribe los autores antes de autorizar su publicación.", code="required", field="authors"
            )

    @staticmethod
    def _product_view(row: Mapping[str, Any], *, owner: bool) -> dict[str, Any]:
        """Author names are public only with the authors' agreement; the director always sees them."""
        view = {
            "id": row["id"],
            "product_type": row["product_type"],
            "title": row["title"],
            "venue": row["venue"],
            "year": row["year"],
            "url": row["url"],
            "authors": row["authors"] if row["authors_public"] else None,
        }
        if owner:
            view["authors"] = row["authors"]
            view["authors_public"] = row["authors_public"]
        return view

    # Imports (TH-01) ---------------------------------------------------------------------------

    def upsert_imported(self, records: list[dict[str, Any]]) -> dict[str, int]:
        """Create or update records from an institutional file, inside the caller's transaction.

        New records are preloaded and never carry phone or WhatsApp. Existing records keep their
        status, their contact data and every field the director already edited.
        """
        counts = {"created": 0, "updated": 0, "unchanged": 0}
        with self._db.transaction() as conn:
            for record in records:
                matches = repository.find_for_import(conn, col_code=record.get("col_code"), name=record["name"])
                if len(matches) > 1:
                    raise ValidationFailed(
                        f"Hay varias fichas con el nombre «{record['name']}»; agrega su código de registro.",
                        code="ambiguous_record",
                        field="name",
                    )
                lines = record.pop("research_lines")
                if not matches:
                    seedbed_id = repository.insert(conn, {**record, "record_status": "preloaded"})
                    repository.replace_lines(conn, seedbed_id, lines)
                    counts["created"] += 1
                    continue
                current = matches[0]
                changed = self._apply_import(conn, current, record, lines)
                counts["updated" if changed else "unchanged"] += 1
        return counts

    def _apply_import(self, conn: Any, current: dict[str, Any], record: dict[str, Any], lines: list[str]) -> bool:
        edited = set(current["director_edited_fields"])
        values = {
            field: value
            for field, value in record.items()
            if field not in edited and current.get(field) != value
        }
        if "director_email" in values:
            values["director_id"] = None  # a new director links again when signing in
        if values:
            repository.update(conn, current["id"], values)
        lines_changed = False
        if "research_lines" not in edited:
            current_lines = repository.lines_for(conn, [current["id"]]).get(current["id"], [])
            if lines != current_lines:
                repository.replace_lines(conn, current["id"], lines)
                lines_changed = True
        return bool(values) or lines_changed

    # Helpers -----------------------------------------------------------------------------------

    @staticmethod
    def _is_owner(actor: Actor, row: Mapping[str, Any]) -> bool:
        return actor.role == DIRECTOR and row["director_email"] == actor.email

    @staticmethod
    def _parse_edit(payload: Mapping[str, Any]) -> dict[str, Any]:
        changes: dict[str, Any] = {}
        if "presentation" in payload:
            changes["presentation"] = optional_text(payload, "presentation", max_length=2000)
        if "requirements" in payload:
            changes["requirements"] = optional_text(payload, "requirements", max_length=1000)
        if "research_lines" in payload:
            raw = payload["research_lines"]
            if not isinstance(raw, list) or not all(isinstance(item, str) for item in raw):
                raise ValidationFailed("Envía las líneas como una lista de textos.", code="invalid_type", field="research_lines")
            lines: list[str] = []
            for item in raw:
                name = item.strip()
                if not name:
                    continue
                if len(name) > 150:
                    raise ValidationFailed("Cada línea admite máximo 150 caracteres.", code="too_long", field="research_lines")
                if name.lower() not in {line.lower() for line in lines}:
                    lines.append(name)
            if not lines:
                raise ValidationFailed(
                    "La ficha debe tener al menos una línea de investigación.", code="required", field="research_lines"
                )
            if len(lines) > MAX_LINES:
                raise ValidationFailed(f"Registra máximo {MAX_LINES} líneas.", code="too_many", field="research_lines")
            changes["research_lines"] = lines
        for field in ("phone", "whatsapp"):
            if field in payload:
                value = optional_text(payload, field, max_length=30)
                if value is not None and not PHONE_PATTERN.match(value):
                    raise ValidationFailed("Escribe un número válido: solo dígitos, espacios, +, ( ) y -.", code="invalid_phone", field=field)
                changes[field] = value
        for field in ("phone_public", "whatsapp_public"):
            if field in payload:
                changes[field] = optional_bool(payload, field)
        return changes

    @staticmethod
    def _apply_contact_rules(row: Mapping[str, Any], changes: Mapping[str, Any]) -> tuple[dict[str, Any], set[str]]:
        """HU-30: a new phone or WhatsApp is published only with an explicit authorization."""
        values: dict[str, Any] = {}
        edited: set[str] = set()
        for field in ("phone", "whatsapp"):
            flag = f"{field}_public"
            number = changes.get(field, row[field])
            public = row[flag]
            if field in changes and changes[field] != row[field]:
                values[field] = changes[field]
                edited.add(field)
                public = bool(changes.get(flag))  # a new number needs a new authorization
            elif changes.get(flag) is not None:
                public = changes[flag]
            if public and number is None:
                raise ValidationFailed("Escribe el número antes de autorizar su publicación.", code="required", field=field)
            if public != row[flag]:
                values[flag] = public
                edited.add(flag)
        return values, edited

    @staticmethod
    def _view(row: Mapping[str, Any], lines: list[str]) -> dict[str, Any]:
        return {
            "id": row["id"],
            "kind": row["kind"],
            "name": row["name"],
            "acronym": _blank(row["acronym"]),
            "area": row["area"],
            "research_group": _blank(row["research_group"]),
            # Official data from the institutional file; only meaningful for research groups.
            "minciencias_category": row["minciencias_category"],
            "department": _blank(row["department"]),
            "presentation": _blank(row["presentation"]),
            "requirements": _blank(row["requirements"]),
            "research_lines": lines,
            "director": {"name": _blank(row["director_name"]), "email": row["director_email"]},
            "record_status": row["record_status"],
            "verified_at": row["verified_at"],
            "updated_at": row["updated_at"],
            # HU-04: a number the director did not authorize is never returned.
            "contact": {
                "phone": row["phone"] if row["phone_public"] else None,
                "whatsapp": row["whatsapp"] if row["whatsapp_public"] else None,
            },
        }
