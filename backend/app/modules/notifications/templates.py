"""Email templates, keyed by the name stored in outbox_email.template.

A template turns the outbox payload into the message. Payloads carry names of seedbeds, numbers and
links only. The email to the director never includes the student's data (HU-18).
"""

from __future__ import annotations

from collections.abc import Callable, Mapping
from dataclasses import dataclass
from typing import Any

SIGNATURE = "\n\n— Atlas · Facultad de Ingeniería, Universidad Nacional de Colombia"


@dataclass(frozen=True)
class EmailMessage:
    subject: str
    text_body: str


Template = Callable[[Mapping[str, Any]], EmailMessage]


def new_application(payload: Mapping[str, Any]) -> EmailMessage:
    """HU-18: to the director, with the link and without personal data of the student."""
    seedbed = payload["seedbed_name"]
    return EmailMessage(
        subject=f"Nueva postulación en {seedbed}",
        text_body=(
            f"Recibiste una nueva postulación en el semillero {seedbed}.\n\n"
            f"Revísala en Atlas para aceptarla o rechazarla:\n{payload['link']}\n\n"
            "Por privacidad, este correo no incluye datos de la persona que se postuló; "
            "los ves al ingresar a Atlas con tu cuenta institucional." + SIGNATURE
        ),
    )


def application_decided(payload: Mapping[str, Any]) -> EmailMessage:
    """HU-21: to the student, with the same result Atlas shows."""
    seedbed = payload["seedbed_name"]
    result = "fue aceptada" if payload["decision"] == "accepted" else "no fue aceptada"
    return EmailMessage(
        subject=f"Resultado de tu postulación a {seedbed}",
        text_body=(
            f"Tu postulación {payload['number']} al semillero {seedbed} {result}.\n\n"
            f"Consulta el detalle en Atlas:\n{payload['link']}" + SIGNATURE
        ),
    )


TEMPLATES: dict[str, Template] = {
    "new_application": new_application,
    "application_decided": application_decided,
}
