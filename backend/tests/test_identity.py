"""Phases 2 and 10: sign-in and roles (HU-08, HU-09, HU-10) and the adult declaration (HU-15)."""

from dataclasses import replace
from datetime import datetime

import pytest
from flask import redirect

from app import create_app
from app.modules.identity.providers import IdentityProviderError, VerifiedIdentity
from app.modules.identity.providers.google import identity_from_claims
from tests.factories import VALID_FORM, insert_call, insert_seedbed, insert_user, make_director, make_student, sign_in


class StubProvider:
    """Stands in for Google: records the redirect and returns a preset identity."""

    def __init__(self):
        self.identity = None
        self.error = None
        self.redirect_uri = None

    def authorize_redirect(self, redirect_uri):
        self.redirect_uri = redirect_uri
        return redirect("https://accounts.google.test/o/oauth2/v2/auth")

    def fetch_identity(self):
        if self.error is not None:
            raise self.error
        return self.identity


@pytest.fixture
def provider():
    return StubProvider()


@pytest.fixture
def app(config, db, clock, provider):
    return create_app(config, database=db, clock=clock, identity_provider=provider)


def institutional(email="ana.perez@unal.edu.co", name="Ana Pérez"):
    return VerifiedIdentity(email=email, full_name=name, email_verified=True, hosted_domain="unal.edu.co")


def _sign_in_with(client, provider, identity, next_path="/"):
    provider.identity = identity
    client.get("/api/v1/auth/login", query_string={"next": next_path})
    return client.get("/api/v1/auth/callback")


# HU-08 -----------------------------------------------------------------------------------------


def test_hu08_login_sends_the_browser_to_the_provider(client, provider):
    response = client.get("/api/v1/auth/login?next=/semilleros/abc")

    assert response.status_code == 302
    assert response.location.startswith("https://accounts.google.test/")
    assert provider.redirect_uri == "https://atlas.test/api/v1/auth/callback"


def test_hu08_institutional_account_returns_to_the_record_it_came_from(client, provider):
    response = _sign_in_with(client, provider, institutional(), next_path="/semilleros/abc")

    assert response.status_code == 302
    assert response.location == "/semilleros/abc"
    me = client.get("/api/v1/me").get_json()
    assert (me["email"], me["role"]) == ("ana.perez@unal.edu.co", "student")


@pytest.mark.parametrize(
    "next_path",
    ["https://evil.example/", "//evil.example/x", "/\\evil.example", "javascript:alert(1)", "semilleros"],
)
def test_hu08_next_only_accepts_internal_relative_paths(client, provider, next_path):
    response = _sign_in_with(client, provider, institutional(), next_path=next_path)

    assert response.location == "/"


@pytest.mark.parametrize(
    "identity",
    [
        pytest.param(VerifiedIdentity("ana@gmail.com", "Ana", True, None), id="other domain"),
        pytest.param(VerifiedIdentity("ana@unal.edu.co", "Ana", False, "unal.edu.co"), id="email not verified"),
        pytest.param(VerifiedIdentity("ana@unal.edu.co", "Ana", True, None), id="hd claim missing"),
        pytest.param(VerifiedIdentity("ana@gmail.com", "Ana", True, "unal.edu.co"), id="hd and email disagree"),
    ],
)
def test_hu08_server_rejects_accounts_outside_the_institution(client, provider, conn, identity):
    response = _sign_in_with(client, provider, identity)

    assert response.location == "/?login_error=domain_not_allowed"
    assert client.get("/api/v1/me").status_code == 401
    assert conn.execute("SELECT count(*) AS n FROM app_user").fetchone()["n"] == 0


def test_hu08_provider_failures_do_not_sign_in(client, provider):
    provider.error = IdentityProviderError("mismatching_state")

    response = client.get("/api/v1/auth/callback")

    assert response.location == "/?login_error=login_failed"
    assert client.get("/api/v1/me").status_code == 401


def test_hu08_no_password_is_stored(conn):
    columns = conn.execute(
        "SELECT table_name, column_name FROM information_schema.columns WHERE table_schema = 'public'"
    ).fetchall()

    assert not [c for c in columns if "password" in c["column_name"] or "hash" in c["column_name"]]


def test_hu08_first_sign_in_creates_the_profile_keyed_by_the_institutional_email(app, provider, conn):
    _sign_in_with(app.test_client(), provider, institutional())
    _sign_in_with(app.test_client(), provider, institutional(email="ANA.PEREZ@unal.edu.co", name="Otro nombre"))

    rows = conn.execute("SELECT email, full_name FROM app_user").fetchall()
    assert rows == [{"email": "ana.perez@unal.edu.co", "full_name": "Ana Pérez"}]


def test_hu08_google_claims_are_mapped_without_trusting_strings(app):
    identity = identity_from_claims({"email": "a@unal.edu.co", "email_verified": "false", "hd": "unal.edu.co"})

    assert identity.email_verified is False


def test_hu08_logout_ends_the_session(client, provider):
    _sign_in_with(client, provider, institutional())

    assert client.post("/api/v1/auth/logout").status_code == 204
    assert client.get("/api/v1/me").status_code == 401


def test_hu08_login_without_google_configured_is_unavailable(config, db, clock):
    client = create_app(config, database=db, clock=clock).test_client()

    assert client.get("/api/v1/auth/login").status_code == 503


# HU-09 -----------------------------------------------------------------------------------------


def test_hu09_director_email_gets_the_director_role_and_seedbed(client, provider, conn):
    seedbed = insert_seedbed(conn, name="Robótica Móvil", director_email="msalcedo@unal.edu.co")

    _sign_in_with(client, provider, institutional(email="msalcedo@unal.edu.co", name="Martín Salcedo"))

    me = client.get("/api/v1/me").get_json()
    assert me["role"] == "director"
    assert me["seedbeds"] == [{"id": str(seedbed), "name": "Robótica Móvil"}]
    linked = conn.execute("SELECT director_id FROM seedbed WHERE id = %s", (seedbed,)).fetchone()["director_id"]
    assert str(linked) == me["id"]


def test_hu09_other_emails_sign_in_as_students(client, provider, conn):
    insert_seedbed(conn, director_email="msalcedo@unal.edu.co")

    _sign_in_with(client, provider, institutional())

    me = client.get("/api/v1/me").get_json()
    assert (me["role"], me["seedbeds"]) == ("student", [])


def test_hu09_director_does_not_see_other_seedbeds_panel(app, conn):
    director = make_director(conn)
    other = make_director(conn)
    client = sign_in(app.test_client(), director["id"])

    assert client.get(f"/api/v1/seedbeds/{other['seedbed_id']}/applications").status_code == 403
    assert client.patch(f"/api/v1/seedbeds/{other['seedbed_id']}", json={"requirements": "x"}).status_code == 403
    assert client.get(f"/api/v1/seedbeds/{director['seedbed_id']}/applications").status_code == 200


def test_hu09_vice_dean_emails_get_the_vice_dean_role(client, provider):
    _sign_in_with(client, provider, institutional(email="vicedecanatura@unal.edu.co"))

    assert client.get("/api/v1/me").get_json()["role"] == "vice_dean"


# HU-10 -----------------------------------------------------------------------------------------

EXTERNAL = VerifiedIdentity("ana.perez@gmail.com", "Ana", True, None)


def test_hu10_a_failed_sign_in_returns_to_the_page_it_came_from(client, provider):
    response = _sign_in_with(client, provider, EXTERNAL, next_path="/semilleros/abc?tab=lineas#requisitos")

    assert response.location == "/semilleros/abc?tab=lineas&login_error=domain_not_allowed#requisitos"


@pytest.mark.parametrize(
    ("error", "code"),
    [("access_denied", "access_denied"), ("mismatching_state", "login_failed"), ("missing_id_token", "login_failed")],
)
def test_hu10_the_reason_distinguishes_cancelling_from_failing(client, provider, error, code):
    provider.error = IdentityProviderError(error)

    assert client.get("/api/v1/auth/callback").location == f"/?login_error={code}"


def test_hu10_help_appears_from_the_third_consecutive_failure(client, provider):
    locations = [_sign_in_with(client, provider, EXTERNAL).location for _ in range(4)]

    assert ["login_help=1" in location for location in locations] == [False, False, True, True]


def test_hu10_signing_in_resets_the_count(client, provider):
    for _ in range(2):
        _sign_in_with(client, provider, EXTERNAL)
    _sign_in_with(client, provider, institutional())
    client.post("/api/v1/auth/logout")

    assert "login_help" not in _sign_in_with(client, provider, EXTERNAL).location


def test_hu10_retrying_does_not_pile_up_parameters(client, provider):
    response = _sign_in_with(client, provider, EXTERNAL, next_path="/?q=robots&login_error=login_failed&login_help=1")

    assert response.location == "/?q=robots&login_error=domain_not_allowed"


def test_hu10_the_email_never_travels_in_the_url_or_the_logs(client, provider, caplog):
    caplog.set_level("DEBUG")

    location = _sign_in_with(client, provider, EXTERNAL).location

    for text in (location, caplog.text):
        assert "ana.perez" not in text and "gmail" not in text


def test_hu10_the_server_says_which_email_is_needed(config, db, clock):
    client = create_app(replace(config, dev_login_enabled=True), database=db, clock=clock).test_client()

    response = client.post("/api/v1/auth/dev-login", json={"email": "ana@gmail.com"})

    assert response.get_json()["message"] == "Solo puedes entrar con tu correo @unal.edu.co"


# Development sign-in ---------------------------------------------------------------------------


def test_login_options_tell_the_frontend_which_methods_exist(client, config, db, clock):
    assert client.get("/api/v1/auth/options").get_json() == {"google": True, "dev_login": False}
    local = create_app(replace(config, dev_login_enabled=True), database=db, clock=clock).test_client()
    assert local.get("/api/v1/auth/options").get_json() == {"google": False, "dev_login": True}


def test_dev_login_does_not_exist_unless_enabled(client):
    assert client.post("/api/v1/auth/dev-login", json={"email": "ana@unal.edu.co"}).status_code == 404


def test_dev_login_applies_the_same_domain_rules(config, db, clock):
    anyone = replace(config, dev_login_enabled=True, dev_login_emails=frozenset({"*"}))
    client = create_app(anyone, database=db, clock=clock).test_client()

    assert client.post("/api/v1/auth/dev-login", json={"email": "ana@gmail.com"}).status_code == 403
    response = client.post("/api/v1/auth/dev-login", json={"email": "Ana@unal.edu.co"})
    assert response.status_code == 200
    assert client.get("/api/v1/me").get_json()["email"] == "ana@unal.edu.co"


def test_dev_login_only_accepts_the_demo_accounts_by_default(config, db, clock, conn):
    """Nobody can enter as someone else, even where it is enabled."""
    client = create_app(replace(config, dev_login_enabled=True), database=db, clock=clock).test_client()
    insert_user(conn, email="ana.perez@unal.edu.co", full_name="Ana Pérez")
    path = "/api/v1/auth/dev-login"

    for email in ("ana.perez@unal.edu.co", "ANA.PEREZ@unal.edu.co", "nueva@unal.edu.co", "vicedecanatura@unal.edu.co"):
        response = client.post(path, json={"email": email})
        assert (response.status_code, response.get_json()["code"]) == (403, "dev_login_not_allowed")
    assert client.get("/api/v1/me").status_code == 401
    assert client.post(path, json={"email": "Estudiante.Demo@unal.edu.co"}).status_code == 200
    assert client.get("/api/v1/me").get_json()["email"] == "estudiante.demo@unal.edu.co"


def test_only_google_confirms_that_the_address_belongs_to_the_person(client, config, db, clock, provider, conn):
    def confirmed(email):
        return conn.execute("SELECT email_confirmed_at FROM app_user WHERE email = %s", (email,)).fetchone()["email_confirmed_at"]

    _sign_in_with(client, provider, institutional())
    first = clock.now()
    assert confirmed("ana.perez@unal.edu.co") == first
    clock.set(first.replace(hour=20))
    _sign_in_with(client, provider, institutional())
    assert confirmed("ana.perez@unal.edu.co") == first, "the first confirmation is kept"

    local = create_app(replace(config, dev_login_enabled=True), database=db, clock=clock).test_client()
    local.post("/api/v1/auth/dev-login", json={"email": "estudiante.demo@unal.edu.co"})
    assert confirmed("estudiante.demo@unal.edu.co") is None


# HU-15 -----------------------------------------------------------------------------------------


def test_hu15_without_the_declaration_a_student_cannot_create_a_profile_or_apply(app, conn):
    student = make_student(conn, declared=False)
    call = insert_call(conn, insert_seedbed(conn))
    client = sign_in(app.test_client(), student["id"])

    consent = client.post("/api/v1/me/consents", json={"purpose": "application", "notice_version": "v1.0"})
    profile = client.patch("/api/v1/me/data", json={"full_name": "Ana Pérez"})
    application = client.post(f"/api/v1/calls/{call}/applications", json=VALID_FORM)

    for response in (consent, profile, application):
        assert response.status_code == 409
        assert response.get_json()["code"] == "adult_declaration_required"
    row = conn.execute("SELECT full_name FROM app_user WHERE id = %s", (student["id"],)).fetchone()
    assert row["full_name"] is None


def test_hu15_without_the_declaration_a_student_keeps_exploring(client, conn):
    student = make_student(conn, declared=False)
    seedbed = insert_seedbed(conn)
    client = sign_in(client, student["id"])

    assert client.get("/api/v1/seedbeds").status_code == 200
    assert client.get(f"/api/v1/seedbeds/{seedbed}").status_code == 200


def test_hu15_declaration_is_recorded_with_date_and_time(client, conn, clock):
    student = make_student(conn, declared=False)
    client = sign_in(client, student["id"])
    first_moment = clock.now()

    first = client.post("/api/v1/me/adult-declaration")
    clock.set(first_moment.replace(hour=18))
    second = client.post("/api/v1/me/adult-declaration")

    assert first.status_code == 200
    assert datetime.fromisoformat(first.get_json()["adult_declared_at"]) == first_moment
    assert datetime.fromisoformat(second.get_json()["adult_declared_at"]) == first_moment, "the first declaration is kept"


def test_hu15_only_students_declare(client, conn):
    director = make_director(conn)

    assert sign_in(client, director["id"]).post("/api/v1/me/adult-declaration").status_code == 403


# Profile photo (PROFILE_PICTURE_ENABLED, off by default) -------------------------------------------

PHOTO = "https://lh3.googleusercontent.com/a/ACg8ocProfilePhoto=s96-c"


def test_profile_picture_is_off_unless_enabled(client, provider):
    _sign_in_with(client, provider, replace(institutional(), picture=PHOTO))

    assert client.get("/api/v1/me").get_json()["picture"] is None


def test_profile_picture_reaches_only_its_owner_and_is_never_stored(config, db, clock, provider, conn):
    app = create_app(replace(config, profile_picture_enabled=True), database=db, clock=clock, identity_provider=provider)
    owner, other = app.test_client(), app.test_client()

    _sign_in_with(owner, provider, replace(institutional(), picture=PHOTO))
    _sign_in_with(other, provider, institutional(email="otra.persona@unal.edu.co"))

    assert owner.get("/api/v1/me").get_json()["picture"] == PHOTO
    assert other.get("/api/v1/me").get_json()["picture"] is None
    columns = conn.execute(
        "SELECT column_name FROM information_schema.columns WHERE table_schema = 'public'"
    ).fetchall()
    assert not [c for c in columns if "picture" in c["column_name"] or "photo" in c["column_name"]]


def test_profile_picture_keeps_google_image_urls():
    assert identity_from_claims({"email": "a@unal.edu.co", "picture": PHOTO}).picture == PHOTO


@pytest.mark.parametrize(
    "value",
    [
        "http://lh3.googleusercontent.com/a/photo",
        "https://evil.example/photo.png",
        "https://googleusercontent.com.evil.example/photo.png",
        "javascript:alert(1)",
        42,
        None,
    ],
)
def test_profile_picture_drops_anything_but_google_image_urls(value):
    assert identity_from_claims({"email": "a@unal.edu.co", "picture": value}).picture is None
