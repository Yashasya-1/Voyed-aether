"""Supabase JWT verification and request user context.

Supports both Supabase signing systems:
  * asymmetric JWT signing keys (RS256/ES256) verified against the project's
    JWKS endpoint `<SUPABASE_URL>/auth/v1/.well-known/jwks.json`;
  * the legacy shared secret (HS256) when SUPABASE_JWT_SECRET is set.
Issuer and audience are always checked. Authorisation decisions about
organisation data are delegated to Postgres RLS by forwarding the user's own
token to the Supabase Data API — the backend never uses the service-role key
to read tenant data on a user's behalf.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

import jwt
from fastapi import Depends, Request
from jwt import PyJWKClient

from .config import Settings, get_settings
from .errors import ConfigurationError, forbidden, unauthorized

_jwks_clients: dict[str, PyJWKClient] = {}
ASYMMETRIC_ALGS = ["RS256", "ES256", "EdDSA"]


@dataclass
class CurrentUser:
    id: str
    email: str | None
    token: str
    claims: dict[str, Any]
    is_super_admin: bool = False
    memberships: list[dict[str, Any]] = field(default_factory=list)

    def org_role(self, org_id: str) -> str | None:
        return next((m["role"] for m in self.memberships if m["organisation_id"] == org_id), None)


def _jwks_client(settings: Settings) -> PyJWKClient:
    url = f"{settings.jwt_issuer}/.well-known/jwks.json"
    if url not in _jwks_clients:
        _jwks_clients[url] = PyJWKClient(url, cache_keys=True, lifespan=600, timeout=10)
    return _jwks_clients[url]


def verify_token(token: str, settings: Settings) -> dict[str, Any]:
    if not settings.supabase_url:
        raise ConfigurationError(["SUPABASE_URL"], "Authentication")
    try:
        header = jwt.get_unverified_header(token)
    except jwt.PyJWTError:
        raise unauthorized("Malformed access token.") from None
    alg = header.get("alg")
    opts = {"require": ["exp", "sub", "aud", "iss"]}
    try:
        if alg == "HS256":
            if not settings.supabase_jwt_secret:
                raise unauthorized("HS256 tokens are not accepted: SUPABASE_JWT_SECRET is not configured.")
            return jwt.decode(token, settings.supabase_jwt_secret.get_secret_value(), algorithms=["HS256"],
                              audience=settings.jwt_audience, issuer=settings.jwt_issuer, options=opts)
        if alg in ASYMMETRIC_ALGS:
            key = _jwks_client(settings).get_signing_key_from_jwt(token)
            return jwt.decode(token, key.key, algorithms=ASYMMETRIC_ALGS,
                              audience=settings.jwt_audience, issuer=settings.jwt_issuer, options=opts)
    except jwt.ExpiredSignatureError:
        raise unauthorized("Session expired. Please sign in again.") from None
    except jwt.PyJWKClientError:
        raise unauthorized("Unable to verify token signing key.") from None
    except jwt.PyJWTError:
        raise unauthorized("Invalid access token.") from None
    raise unauthorized("Unsupported token algorithm.")


def _bearer(request: Request) -> str:
    auth = request.headers.get("authorization", "")
    scheme, _, token = auth.partition(" ")
    if scheme.lower() != "bearer" or not token:
        raise unauthorized()
    return token.strip()


async def get_current_user(request: Request, settings: Settings = Depends(get_settings)) -> CurrentUser:
    token = _bearer(request)
    claims = verify_token(token, settings)
    if claims.get("role") != "authenticated":
        raise unauthorized("Token is not an authenticated user session.")
    user = CurrentUser(id=claims["sub"], email=claims.get("email"), token=token, claims=claims)
    # Load profile + memberships through RLS using the user's own token.
    from .supabase_rest import SupabaseRest
    rest = SupabaseRest(settings)
    profile = await rest.select_one(token, "profiles", {"select": "is_super_admin", "id": f"eq.{user.id}"})
    user.is_super_admin = bool(profile and profile.get("is_super_admin"))
    user.memberships = await rest.select(token, "organisation_memberships",
                                         {"select": "organisation_id,role,organisations(name,slug)", "user_id": f"eq.{user.id}"})
    return user


async def require_super_admin(user: CurrentUser = Depends(get_current_user)) -> CurrentUser:
    if not user.is_super_admin:
        raise forbidden("Super administrator role required.")
    return user
