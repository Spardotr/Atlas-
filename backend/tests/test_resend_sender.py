"""Phase 9: the Resend client, with simulated HTTP responses. The real API is never called."""

import json

import httpx
import pytest

from app.modules.notifications.senders import (
    DailyQuotaExceeded,
    PermanentDeliveryError,
    SendingSuspended,
    TemporaryDeliveryError,
)
from app.modules.notifications.senders.resend import ResendSender
from app.modules.notifications.templates import EmailMessage

MESSAGE = EmailMessage(subject="Nueva postulación", text_body="Texto", html_body="<p>HTML</p>")


def _sender(handler):
    client = httpx.Client(transport=httpx.MockTransport(handler))
    return ResendSender(api_key="re_test_key", from_address="Atlas <onboarding@resend.dev>", client=client)


def _send(handler):
    return _sender(handler).send("delivered@resend.dev", MESSAGE, idempotency_key="outbox-42")


def _error(status, name, *, headers=None, message="x"):
    return lambda request: httpx.Response(
        status, json={"statusCode": status, "name": name, "message": message}, headers=headers
    )


def test_phase9_sends_the_email_and_returns_resends_id():
    requests = []

    def handler(request):
        requests.append(request)
        return httpx.Response(200, json={"id": "49a3999c-0ce1-4ea6-ab68-afcd6dc2e794"})

    assert _send(handler) == "49a3999c-0ce1-4ea6-ab68-afcd6dc2e794"

    (request,) = requests
    assert (request.method, str(request.url)) == ("POST", "https://api.resend.com/emails")
    assert request.headers["authorization"] == "Bearer re_test_key"
    assert request.headers["idempotency-key"] == "outbox-42"
    assert json.loads(request.content) == {
        "from": "Atlas <onboarding@resend.dev>",
        "to": ["delivered@resend.dev"],
        "subject": "Nueva postulación",
        "text": "Texto",
        "html": "<p>HTML</p>",
    }


def test_phase9_an_accepted_email_without_an_id_is_still_accepted():
    assert _send(lambda request: httpx.Response(200, text="ok")) is None


def test_phase9_rate_limit_is_temporary_and_keeps_retry_after():
    with pytest.raises(TemporaryDeliveryError) as caught:
        _send(_error(429, "rate_limit_exceeded", headers={"retry-after": "7"}))

    assert (caught.value.code, caught.value.retry_after) == ("429 rate_limit_exceeded", 7.0)


@pytest.mark.parametrize("value", ["", "mañana", "-5", "999999"])
def test_phase9_an_unusable_retry_after_is_ignored(value):
    with pytest.raises(TemporaryDeliveryError) as caught:
        _send(_error(429, "rate_limit_exceeded", headers={"retry-after": value.encode("utf-8")}))

    assert caught.value.retry_after is None


@pytest.mark.parametrize(
    ("status", "name"),
    [(500, "application_error"), (503, "application_error"), (409, "concurrent_idempotent_requests")],
)
def test_phase9_server_errors_are_temporary(status, name):
    with pytest.raises(TemporaryDeliveryError) as caught:
        _send(_error(status, name))

    assert caught.value.code == f"{status} {name}"


@pytest.mark.parametrize("error", [httpx.ConnectTimeout, httpx.ReadTimeout, httpx.ConnectError])
def test_phase9_network_errors_are_temporary(error):
    def handler(request):
        raise error("cannot reach delivered@resend.dev", request=request)

    with pytest.raises(TemporaryDeliveryError) as caught:
        _send(handler)

    assert caught.value.code == error.__name__


def test_phase9_daily_quota_is_its_own_case():
    with pytest.raises(DailyQuotaExceeded):
        _send(_error(429, "daily_quota_exceeded"))


@pytest.mark.parametrize(("status", "name"), [(429, "monthly_quota_exceeded"), (403, "email_above_quota")])
def test_phase9_monthly_quota_suspends_sending(status, name):
    with pytest.raises(SendingSuspended):
        _send(_error(status, name))


@pytest.mark.parametrize(
    ("status", "name"),
    [
        (400, "validation_error"),
        (401, "missing_api_key"),
        (403, "validation_error"),
        (422, "validation_error"),
        (409, "invalid_idempotent_request"),
    ],
)
def test_phase9_wrong_requests_are_permanent(status, name):
    with pytest.raises(PermanentDeliveryError) as caught:
        _send(_error(status, name))

    assert caught.value.code == f"{status} {name}"


def test_phase9_error_messages_are_never_kept_because_they_quote_addresses():
    quoted = "You can only send testing emails to your own email address (someone@example.com)."

    with pytest.raises(PermanentDeliveryError) as caught:
        _send(_error(403, "validation_error", message=quoted))

    assert "someone@example.com" not in str(caught.value) + repr(caught.value)


@pytest.mark.parametrize("response", [httpx.Response(502, text="<html>"), httpx.Response(503, json=["x"])])
def test_phase9_unreadable_errors_are_handled(response):
    with pytest.raises(TemporaryDeliveryError) as caught:
        _send(lambda request: response)

    assert caught.value.code == f"{response.status_code} unknown"


def test_no_test_can_reach_the_network():
    sender = ResendSender(api_key="k", from_address="a@x.org")

    with pytest.raises(AssertionError, match="network"):
        sender.send("delivered@resend.dev", MESSAGE, idempotency_key="outbox-1")
