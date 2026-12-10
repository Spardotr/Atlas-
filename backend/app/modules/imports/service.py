"""TH-01: parse and validate the institutional CSV, then hand the records to the catalog."""

from __future__ import annotations

import csv
import io
import re
import unicodedata
from typing import Any

from app.modules.catalog.service import AREAS, CatalogService
from app.shared.auth import VICE_DEAN, Actor, require_role
from app.shared.db import Database
from app.shared.errors import ValidationFailed

REQUIRED_COLUMNS = ("name", "area", "research_group", "director_email", "research_lines")
OPTIONAL_COLUMNS = (
    "acronym",
    "department",
    "director_name",
    "presentation",
    "requirements",
    "col_code",
    "kind",
    "minciencias_category",
)
KINDS = ("seedbed", "research_group")
# Minciencias category of a research group. The file may use the stored value or its Spanish label.
MINCIENCIAS_CATEGORIES = {
    "a1": "A1",
    "a": "A",
    "b": "B",
    "c": "C",
    "recognized": "recognized",
    "reconocido": "recognized",
    "not_applicable": "not_applicable",
    "no aplica": "not_applicable",
}
LIMITS = {
    "name": 200,
    "acronym": 30,
    "area": 60,
    "research_group": 200,
    "department": 200,
    "director_name": 150,
    "director_email": 150,
    "presentation": 2000,
    "requirements": 1000,
    "research_lines": 2000,
    "col_code": 40,
}
LINE_SEPARATOR = "|"
MAX_ROWS = 2000
MAX_REPORTED_ERRORS = 50
EMAIL = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


class ImportService:
    def __init__(self, db: Database, catalog: CatalogService) -> None:
        self._db = db
        self._catalog = catalog

    def import_csv(self, actor: Actor | None, content: bytes) -> dict[str, int]:
        """All rows or none. `actor` is None only for the command-line import, run by operators."""
        if actor is not None:
            require_role(actor, VICE_DEAN, message="Solo la Vicedecanatura puede cargar fichas.")
        records = parse_seedbeds_csv(content)
        with self._db.transaction():
            counts = self._catalog.upsert_imported(records)
        return {"total": len(records), **counts}


def parse_seedbeds_csv(content: bytes) -> list[dict[str, Any]]:
    try:
        text = unicodedata.normalize("NFC", content.decode("utf-8-sig"))
    except UnicodeDecodeError:
        raise ValidationFailed("El archivo debe estar codificado en UTF-8.", code="invalid_encoding", field="file") from None
    if not text.strip():
        raise ValidationFailed("El archivo está vacío.", code="empty_file", field="file")
    delimiter = ";" if text.splitlines()[0].count(";") > text.splitlines()[0].count(",") else ","
    reader = csv.DictReader(io.StringIO(text), delimiter=delimiter)
    headers = [header.strip().lower() for header in reader.fieldnames or []]
    for column in REQUIRED_COLUMNS:
        if column not in headers:
            raise ValidationFailed(f"Falta la columna «{column}».", code="missing_column", field=column)
    reader.fieldnames = headers

    records: list[dict[str, Any]] = []
    problems: list[dict[str, Any]] = []
    seen: dict[str, int] = {}
    for row in reader:
        line = reader.line_num
        if len(records) >= MAX_ROWS:
            raise ValidationFailed(f"El archivo admite máximo {MAX_ROWS} fichas.", code="too_many_rows", field="file")
        values = {column: (row.get(column) or "").strip() or None for column in REQUIRED_COLUMNS + OPTIONAL_COLUMNS}
        if not any(values.values()):
            continue  # blank line
        if values.get("kind") is None:
            values.pop("kind")  # absent: new records default to a semillero and existing ones keep their kind
        else:
            values["kind"] = values["kind"].lower()
        if "minciencias_category" not in headers:
            values.pop("minciencias_category")  # absent column: existing records keep their category
        elif values["minciencias_category"] is not None:
            raw = values["minciencias_category"]
            values["minciencias_category"] = MINCIENCIAS_CATEGORIES.get(" ".join(_normalize(raw).split()), raw)
        errors = _validate(values)
        key = (values.get("col_code") or _normalize(values.get("name") or "")).lower()
        if key and key in seen:
            errors.append(("name", f"La ficha se repite (ya aparece en la línea {seen[key]})."))
        seen.setdefault(key, line)
        if errors:
            problems.extend({"line": line, "field": field, "message": message} for field, message in errors)
            continue
        values["director_email"] = values["director_email"].lower()
        lines = values.pop("research_lines")
        values["research_lines"] = [item.strip() for item in (lines or "").split(LINE_SEPARATOR) if item.strip()]
        records.append(values)

    if problems:
        first = problems[0]
        raise ValidationFailed(
            f"No se cargó ninguna ficha: el archivo tiene {len(problems)} error(es). "
            f"Línea {first['line']}: {first['message']}",
            code="invalid_csv",
            field=first["field"],
            details=problems[:MAX_REPORTED_ERRORS],
        )
    if not records:
        raise ValidationFailed("El archivo no tiene fichas.", code="empty_file", field="file")
    return records


def _validate(values: dict[str, Any]) -> list[tuple[str, str]]:
    errors: list[tuple[str, str]] = []
    labels = {
        "name": "el nombre",
        "area": "el área",
        "research_group": "el grupo",
        "director_email": "el correo del director",
        "research_lines": "la línea de investigación",
    }
    for column in REQUIRED_COLUMNS:
        if not values.get(column):
            errors.append((column, f"Falta {labels[column]}."))
    for column, limit in LIMITS.items():
        if values.get(column) and len(values[column]) > limit:
            errors.append((column, f"Supera {limit} caracteres."))
    # Every record has at least one research line (Vicedecanatura): "|" alone is still empty.
    lines = values.get("research_lines")
    if lines and not any(item.strip() for item in lines.split(LINE_SEPARATOR)):
        errors.append(("research_lines", "Falta la línea de investigación."))
    if values.get("area") and values["area"] not in AREAS:
        errors.append(("area", f"El área «{values['area']}» no está en la lista de áreas del catálogo."))
    if values.get("kind") and values["kind"] not in KINDS:
        errors.append(("kind", f"El tipo «{values['kind']}» no es válido: usa seedbed o research_group."))
    category = values.get("minciencias_category")
    if category and category not in MINCIENCIAS_CATEGORIES.values():
        errors.append((
            "minciencias_category",
            f"La categoría Minciencias «{category}» no es válida: usa A1, A, B, C, Reconocido o No aplica.",
        ))
    if values.get("director_email") and not EMAIL.match(values["director_email"]):
        errors.append(("director_email", "El correo del director no es válido."))
    return errors


def _normalize(value: str) -> str:
    decomposed = unicodedata.normalize("NFD", value.strip().lower())
    return "".join(char for char in decomposed if not unicodedata.combining(char))
