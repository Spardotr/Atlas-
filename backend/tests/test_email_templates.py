"""The emails themselves: Spanish, text and HTML, and no personal data where it does not belong."""

import pytest

from app.modules.notifications.templates import TEMPLATES

PAYLOADS = {
    "new_application": {"seedbed_name": "Robótica Móvil", "link": "https://atlas.test/director/postulaciones/1"},
    "application_decided": {
        "seedbed_name": "Robótica Móvil",
        "number": "ATL-2026-0001",
        "decision": "accepted",
        "link": "https://atlas.test/mi-cuenta?tab=postulaciones",
    },
    "call_opened": {
        "seedbed_name": "Robótica Móvil",
        "closes_on": "15/12/2026",
        "seats": 3,
        "link": "https://atlas.test/semilleros/1",
        "revoke_link": "https://atlas.test/mi-cuenta?tab=autorizaciones",
    },
    "application_pending": {
        "application_id": "1",
        "seedbed_name": "Robótica Móvil",
        "number": "ATL-2026-0001",
        "link": "https://atlas.test/mi-cuenta?tab=postulaciones",
    },
}


def test_every_template_has_an_example_here():
    assert set(PAYLOADS) == set(TEMPLATES)


@pytest.mark.parametrize("name", sorted(PAYLOADS))
def test_templates_have_a_text_and_an_html_version_with_the_link(name):
    payload = PAYLOADS[name]

    message = TEMPLATES[name](payload)

    assert "Robótica Móvil" in message.subject
    for body in (message.text_body, message.html_body):
        assert payload["link"] in body
        assert "Robótica Móvil" in body
        assert "{{" not in body and "{%" not in body
    assert message.html_body.startswith("<!doctype html>")


def test_html_escapes_the_values_and_the_text_version_does_not():
    payload = {**PAYLOADS["new_application"], "seedbed_name": "<b>R&D</b>"}

    message = TEMPLATES["new_application"](payload)

    assert "&lt;b&gt;R&amp;D&lt;/b&gt;" in message.html_body
    assert "<b>R&D</b>" in message.text_body


def test_the_subject_is_always_one_line():
    payload = {**PAYLOADS["new_application"], "seedbed_name": "Robótica\r\nBcc: otra@unal.edu.co"}

    subject = TEMPLATES["new_application"](payload).subject

    assert "\n" not in subject and "\r" not in subject


@pytest.mark.parametrize(("decision", "text"), [("accepted", "fue aceptada"), ("rejected", "no fue aceptada")])
def test_hu21_the_email_says_the_decision(decision, text):
    message = TEMPLATES["application_decided"]({**PAYLOADS["application_decided"], "decision": decision})

    assert text in message.text_body and text in message.html_body


def test_hu14_the_email_says_when_it_closes_the_seats_and_how_to_revoke():
    payload = PAYLOADS["call_opened"]

    message = TEMPLATES["call_opened"](payload)

    for body in (message.text_body, message.html_body):
        for value in ("15/12/2026", "3", "cupos", payload["link"], payload["revoke_link"]):
            assert value in body
    assert "1 cupo." in TEMPLATES["call_opened"]({**payload, "seats": 1}).text_body


def test_hu22_the_email_says_the_application_is_still_under_review():
    message = TEMPLATES["application_pending"](PAYLOADS["application_pending"])

    for body in (message.text_body, message.html_body):
        assert "ATL-2026-0001" in body and "sigue en revisión" in body
