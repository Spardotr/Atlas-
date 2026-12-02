"""Sign-in, sign-out, the current user and the adult declaration (HU-08, HU-09, HU-15)."""

from __future__ import annotations

import logging
from typing import Any
from urllib.parse import urlsplit

from flask import Blueprint, redirect, request, session
from werkzeug.wrappers import Response

from app.container import container
from app.modules.identity.providers import IdentityProviderError, VerifiedIdentity
from app.shared.auth import Actor, login_required, session_picture, sign_in_session, sign_out_session
from app.shared.errors import NotFound, PermissionDenied, ServiceUnavailable, ValidationFailed
from app.shared.validation import json_object, reject_unknown

logger = logging.getLogger(__name__)

bp = Blueprint("identity", __name__)

NEXT_KEY = "login_next"


def safe_next(value: str | None) -> str:
    """Only internal relative paths: never another host, scheme or protocol-relative URL (HU-08)."""
    if not value or not value.startswith("/") or value.startswith("//") or "\\" in value:
        return "/"
    if any(ord(char) < 32 for char in value):
        return "/"
    parts = urlsplit(value)
    if parts.scheme or parts.netloc:
        return "/"
    return value


@bp.get("/auth/options")
def login_options() -> dict[str, bool]:
    """Which sign-in methods this environment offers, so the frontend shows the right buttons."""
    services = container()
    return {"google": services.identity_provider is not None, "dev_login": services.config.dev_login_enabled}


@bp.get("/auth/login")
def login() -> Response:
    provider = container().identity_provider
    if provider is None:
        raise ServiceUnavailable("El inicio de sesión con Google no está configurado en este ambiente.", code="login_unavailable")
    next_path = safe_next(request.args.get("next"))
    response = provider.authorize_redirect(_callback_url())
    session[NEXT_KEY] = next_path
    return response


@bp.get("/auth/callback")
def callback() -> Response:
    services = container()
    next_path = safe_next(session.pop(NEXT_KEY, None))
    if services.identity_provider is None:
        return redirect("/ingresar?error=login_unavailable")
    try:
        identity = services.identity_provider.fetch_identity()
        actor = services.identity.sign_in(identity)
    except IdentityProviderError as error:
        logger.info("Sign-in failed at the provider (%s)", error)
        return redirect("/ingresar?error=login_failed")
    except PermissionDenied:
        return redirect("/ingresar?error=domain")
    sign_in_session(actor.id, picture=identity.picture if services.config.profile_picture_enabled else None)
    return redirect(next_path)


@bp.post("/auth/dev-login")
def dev_login() -> dict[str, Any]:
    """Local development only: sign in as any institutional email, without Google."""
    services = container()
    if not services.config.dev_login_enabled:
        raise NotFound()
    payload = json_object()
    reject_unknown(payload, ("email",))
    email = str(payload.get("email") or "").strip().lower()
    if "@" not in email:
        raise ValidationFailed("Escribe tu correo institucional.", code="required", field="email")
    identity = VerifiedIdentity(email=email, full_name=None, email_verified=True, hosted_domain=email.rpartition("@")[2])
    actor = services.identity.sign_in(identity)
    sign_in_session(actor.id)
    return _me(actor)


@bp.post("/auth/logout")
@login_required
def logout(actor: Actor) -> tuple[str, int]:
    sign_out_session()
    return "", 204


@bp.get("/me")
@login_required
def me(actor: Actor) -> dict[str, Any]:
    return _me(actor)


@bp.post("/me/adult-declaration")
@login_required
def declare_adult(actor: Actor) -> dict[str, Any]:
    return {"adult_declared_at": container().identity.declare_adult(actor)}


def _me(actor: Actor) -> dict[str, Any]:
    """Profile and role, plus the profile photo for its owner when PROFILE_PICTURE_ENABLED is on."""
    services = container()
    picture = session_picture() if services.config.profile_picture_enabled else None
    return {**services.identity.describe(actor), "picture": picture}


def _callback_url() -> str:
    return container().config.public_base_url.rstrip("/") + "/api/v1/auth/callback"
