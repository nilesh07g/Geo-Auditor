"""Supabase JWT verification for protected API routes."""

from dataclasses import dataclass
from functools import lru_cache
from typing import Any
from uuid import UUID

import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from jwt import PyJWKClient
from jwt.exceptions import PyJWKClientConnectionError, PyJWTError

from config import settings


ASYMMETRIC_JWT_ALGORITHMS = frozenset({"ES256", "RS256"})
JWKS_CACHE_SECONDS = 300
JWKS_TIMEOUT_SECONDS = 5

bearer_scheme = HTTPBearer(auto_error=False)


@dataclass(frozen=True)
class AuthenticatedUser:
    """Identity and verified claims extracted from a Supabase access token."""

    id: UUID
    claims: dict[str, Any]


@lru_cache(maxsize=1)
def get_jwks_client(jwks_url: str) -> PyJWKClient:
    """Create a cached JWKS client for the configured Supabase project."""
    return PyJWKClient(
        jwks_url,
        cache_jwk_set=True,
        lifespan=JWKS_CACHE_SECONDS,
        timeout=JWKS_TIMEOUT_SECONDS,
    )


def _unauthorized() -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Missing or invalid access token.",
        headers={"WWW-Authenticate": "Bearer"},
    )


def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
) -> AuthenticatedUser:
    """Verify a Supabase access token and return its authenticated user."""
    if credentials is None:
        raise _unauthorized()

    if not settings.SUPABASE_URL:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Supabase authentication is not configured.",
        )

    algorithm = settings.SUPABASE_JWT_ALGORITHM
    if algorithm not in ASYMMETRIC_JWT_ALGORITHMS:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Configure Supabase to use an ES256 or RS256 signing key.",
        )

    issuer = f"{settings.SUPABASE_URL}/auth/v1"
    jwks_url = f"{issuer}/.well-known/jwks.json"
    jwks_client = get_jwks_client(jwks_url)

    try:
        signing_key = jwks_client.get_signing_key_from_jwt(credentials.credentials)
        claims = jwt.decode(
            credentials.credentials,
            signing_key.key,
            algorithms=[algorithm],
            audience=settings.SUPABASE_JWT_AUDIENCE,
            issuer=issuer,
            options={"require": ["exp", "sub", "aud", "iss", "role"]},
        )
    except PyJWKClientConnectionError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Unable to retrieve Supabase signing keys.",
        ) from exc
    except PyJWTError as exc:
        raise _unauthorized() from exc

    subject = claims.get("sub")
    if claims.get("role") != "authenticated" or not isinstance(subject, str):
        raise _unauthorized()

    try:
        user_id = UUID(subject)
    except ValueError as exc:
        raise _unauthorized() from exc

    return AuthenticatedUser(id=user_id, claims=claims)
