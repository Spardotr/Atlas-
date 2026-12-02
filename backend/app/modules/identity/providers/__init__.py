"""Identity providers. Each one returns the identity that the provider verified, or fails.

Google is used in deployed environments. Tests use a stub, and local development signs in through
POST /auth/dev-login, which builds a VerifiedIdentity directly. The service applies the same domain
rules to every provider.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol

from werkzeug.wrappers import Response


@dataclass(frozen=True)
class VerifiedIdentity:
    email: str
    full_name: str | None
    email_verified: bool
    hosted_domain: str | None
    # Profile photo URL. Only its owner sees it, and it lives in the session, never in the database.
    picture: str | None = None


class IdentityProviderError(Exception):
    """The provider could not complete the sign-in (cancelled, invalid state, bad token)."""


class IdentityProvider(Protocol):
    def authorize_redirect(self, redirect_uri: str) -> Response:
        """Redirect the browser to the provider."""

    def fetch_identity(self) -> VerifiedIdentity:
        """Complete the sign-in on the callback request and return the verified claims."""
