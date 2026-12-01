"""Google Workspace sign-in with OpenID Connect (Authlib).

Authlib keeps the state and nonce in the session, exchanges the code and validates the ID token:
signature against Google's keys, issuer, audience, expiry and nonce. The `hd` parameter sent to
Google only pre-selects the account; the service checks the `hd` and `email_verified` claims.
"""

from __future__ import annotations

from typing import Any

from authlib.integrations.base_client.errors import OAuthError
from authlib.integrations.flask_client import OAuth
from flask import Flask
from werkzeug.wrappers import Response

from app.modules.identity.providers import IdentityProviderError, VerifiedIdentity

GOOGLE_DISCOVERY_URL = "https://accounts.google.com/.well-known/openid-configuration"


class GoogleIdentityProvider:
    def __init__(self, app: Flask, *, client_id: str, client_secret: str, hosted_domain: str) -> None:
        oauth = OAuth(app)
        self._client = oauth.register(
            name="google",
            client_id=client_id,
            client_secret=client_secret,
            server_metadata_url=GOOGLE_DISCOVERY_URL,
            client_kwargs={"scope": "openid email profile"},
        )
        self._hosted_domain = hosted_domain

    def authorize_redirect(self, redirect_uri: str) -> Response:
        return self._client.authorize_redirect(redirect_uri, hd=self._hosted_domain, prompt="select_account")

    def fetch_identity(self) -> VerifiedIdentity:
        try:
            token = self._client.authorize_access_token()
        except OAuthError as error:
            raise IdentityProviderError(error.error) from None
        claims: dict[str, Any] | None = token.get("userinfo")
        if not claims:
            raise IdentityProviderError("missing_id_token")
        return identity_from_claims(claims)


def identity_from_claims(claims: dict[str, Any]) -> VerifiedIdentity:
    return VerifiedIdentity(
        email=str(claims.get("email") or ""),
        full_name=claims.get("name"),
        email_verified=claims.get("email_verified") in (True, "true"),
        hosted_domain=claims.get("hd"),
    )
