"""Email templates in Spanish, keyed by the name stored in outbox_email.template.

Each one has a text and an HTML version (<name>.txt and <name>.html). A template turns the outbox
payload into the message. Payloads carry names of seedbeds, numbers, dates and links only: the email
to the director never includes the student's data (HU-18).
"""

from __future__ import annotations

from collections.abc import Callable, Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from jinja2 import Environment, FileSystemLoader, StrictUndefined, select_autoescape


@dataclass(frozen=True)
class EmailMessage:
    subject: str
    text_body: str
    html_body: str | None = None


Template = Callable[[Mapping[str, Any]], EmailMessage]

_env = Environment(
    loader=FileSystemLoader(Path(__file__).parent),
    autoescape=select_autoescape(["html"]),
    undefined=StrictUndefined,  # a missing value fails instead of sending an incomplete email
    trim_blocks=True,
    lstrip_blocks=True,
)


def _template(name: str, subject: str) -> Template:
    subject_template = _env.from_string(subject)  # plain text: from_string does not autoescape

    def render(payload: Mapping[str, Any]) -> EmailMessage:
        values = dict(payload)
        return EmailMessage(
            subject=" ".join(subject_template.render(values).split()),  # one line: no header injection
            text_body=_env.get_template(f"{name}.txt").render(values).strip() + "\n",
            html_body=_env.get_template(f"{name}.html").render(values),
        )

    return render


TEMPLATES: dict[str, Template] = {
    # HU-18: to the director, with the link and without personal data of the student.
    "new_application": _template("new_application", "Nueva postulación en {{ seedbed_name }}"),
    # HU-21: to the student, with the same result Atlas shows.
    "application_decided": _template("application_decided", "Resultado de tu postulación a {{ seedbed_name }}"),
    # HU-14: to the students who asked for it, when a call opens.
    "call_opened": _template("call_opened", "{{ seedbed_name }} abrió convocatoria"),
    # HU-22: to the student, when the application is still unanswered after some days.
    "application_pending": _template("application_pending", "Tu postulación a {{ seedbed_name }} sigue en revisión"),
}
