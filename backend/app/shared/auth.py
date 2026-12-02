"""Session handling and the authenticated actor.

The session cookie (HttpOnly, SameSite=Lax, Secure outside localhost) stores only the user id.
Routes obtain the actor here; services decide what the actor may do.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime
from functools import wraps
from typing import Any, TypeVar
from uuid import UUID

from flask import g, session

from app.shared.errors import AuthenticationRequired, PermissionDenied

SESSION_USER_KEY = "user_id"
SESSION_PICTURE_KEY = "picture"

STUDENT = "student"
DIRECTOR = "director"
VICE_DEAN = "vice_dean"


@dataclass(frozen=True)
class Actor:
    id: UUID
    email: str
    full_name: str | None
    role: str
    adult_declared_at: datetime | None


def sign_in_session(user_id: UUID, *, picture: str | None = None) -> None:
    # A fresh session on every sign-in prevents session fixation.
    session.clear()
    session[SESSION_USER_KEY] = str(user_id)
    if picture:
        session[SESSION_PICTURE_KEY] = picture


def session_picture() -> str | None:
    """The signed-in user's profile photo URL, when the provider sent one. Never stored in the database."""
    return session.get(SESSION_PICTURE_KEY)


def sign_out_session() -> None:
    session.clear()
    g.pop("actor", None)


def current_actor() -> Actor | None:
    if "actor" in g:
        return g.actor
    actor = None
    raw = session.get(SESSION_USER_KEY)
    if raw:
        from app.container import container  # imported here: the container imports the modules

        try:
            actor = container().identity.get_actor(UUID(raw))
        except ValueError:
            actor = None
        if actor is None:
            session.clear()  # deleted profile or tampered value
    g.actor = actor
    return actor


def require_actor() -> Actor:
    actor = current_actor()
    if actor is None:
        raise AuthenticationRequired()
    return actor


def require_role(actor: Actor, *roles: str, message: str | None = None) -> None:
    if actor.role not in roles:
        raise PermissionDenied(message)


F = TypeVar("F", bound=Callable[..., Any])


def login_required(view: F) -> F:
    """Passes the authenticated actor as the view's first argument; 401 without a session."""

    @wraps(view)
    def wrapper(*args: Any, **kwargs: Any) -> Any:
        return view(require_actor(), *args, **kwargs)

    return wrapper  # type: ignore[return-value]
