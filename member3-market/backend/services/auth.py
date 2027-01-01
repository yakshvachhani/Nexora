"""Authentication verification against Member 1 (/api/v1/core/auth/me).

Security contract:
- Never trust a user_id from a frontend form or query param as proof of identity.
- Protected endpoints forward the Authorization Bearer token to Member 1.
- Local demo identities are allowed ONLY when DEMO_AUTH_ENABLED=true in non-production.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional

import httpx
from fastapi import Depends, Header, Request

from backend.config import get_settings
from backend.services.supabase_auth import (
    SupabaseAuthError,
    SupabaseIdentity,
    extract_bearer_token,
    verify_supabase_jwt,
)
from backend.utils.envelopes import MarketAPIError


@dataclass(frozen=True)
class AuthenticatedUser:
    id: int
    name: str
    roles: list[str] = field(default_factory=list)
    language: str = "en"
    is_demo_auth: bool = False
    auth_uid: Optional[str] = None
    email: Optional[str] = None
    auth_provider: str = "core"

    def has_role(self, *allowed: str) -> bool:
        norm = {r.lower() for r in self.roles}
        return any(a.lower() in norm for a in allowed)


DEMO_USERS: dict[str, AuthenticatedUser] = {
    "demo-user-token": AuthenticatedUser(
        id=1, name="Demo User", roles=["user"], language="en", is_demo_auth=True
    ),
    "demo-user-2-token": AuthenticatedUser(
        id=2, name="Demo Investor 2", roles=["user"], language="en", is_demo_auth=True
    ),
    "demo-admin-token": AuthenticatedUser(
        id=99, name="Demo Staff Admin", roles=["admin", "staff", "user"], language="en", is_demo_auth=True
    ),
}


async def _verify_with_core(token: str) -> AuthenticatedUser:
    settings = get_settings()
    url = f"{settings.core_api_base.rstrip('/')}/auth/me"
    try:
        async with httpx.AsyncClient(timeout=settings.strict_auth_timeout_seconds) as client:
            resp = await client.get(url, headers={"Authorization": f"Bearer {token}"})
    except httpx.RequestError as exc:
        raise MarketAPIError(
            "AUTH_SERVICE_UNAVAILABLE",
            "Unable to reach Core authentication service to verify session.",
            status_code=503,
        ) from exc

    if resp.status_code in (401, 403):
        raise MarketAPIError(
            "UNAUTHORIZED",
            "Invalid or expired authentication token.",
            status_code=401,
        )
    if resp.status_code >= 500:
        raise MarketAPIError(
            "AUTH_SERVICE_ERROR",
            "Core authentication service returned an error.",
            status_code=503,
        )

    body = resp.json()
    if not body.get("success") or not isinstance(body.get("data"), dict):
        raise MarketAPIError(
            "UNAUTHORIZED",
            "Authentication verification failed.",
            status_code=401,
        )

    data = body["data"]
    user_id = data.get("id")
    if not isinstance(user_id, int) or user_id <= 0:
        raise MarketAPIError(
            "UNAUTHORIZED",
            "Core authentication response did not include a valid user identity.",
            status_code=401,
        )
    return AuthenticatedUser(
        id=user_id,
        name=str(data.get("name") or "User"),
        roles=[str(r) for r in (data.get("roles") or ["user"])],
        language=str(data.get("language") or "en"),
        is_demo_auth=False,
    )


def _identity_to_auth_user(identity: SupabaseIdentity) -> AuthenticatedUser:
    return AuthenticatedUser(
        id=identity.user_id,
        name=identity.name,
        roles=identity.roles,
        language=identity.language,
        is_demo_auth=False,
        auth_uid=identity.auth_uid,
        email=identity.email,
        auth_provider="supabase",
    )


async def get_current_user(
    request: Request,
    authorization: Optional[str] = Header(default=None),
    x_demo_user: Optional[str] = Header(default=None, alias="X-Demo-User"),
) -> AuthenticatedUser:
    """FastAPI dependency returning verified AuthenticatedUser or raising 401/503."""
    settings = get_settings()
    token = extract_bearer_token(authorization)

    if token:
        if settings.demo_auth_enabled and not settings.is_production and token in DEMO_USERS:
            return DEMO_USERS[token]
        jwks_url = settings.effective_supabase_jwks_url
        if jwks_url:
            cached_err = getattr(request.state, "supabase_auth_error", None)
            if isinstance(cached_err, SupabaseAuthError):
                raise MarketAPIError(cached_err.code, cached_err.message, status_code=cached_err.status_code)
            cached_ident = getattr(request.state, "supabase_identity", None)
            if isinstance(cached_ident, SupabaseIdentity):
                return _identity_to_auth_user(cached_ident)
            try:
                identity = verify_supabase_jwt(
                    token,
                    jwks_url=jwks_url,
                    audience=settings.supabase_jwt_audience,
                    issuer=settings.effective_supabase_issuer,
                    cache_ttl_seconds=settings.supabase_jwks_cache_ttl_seconds,
                    default_role="user",
                )
                return _identity_to_auth_user(identity)
            except SupabaseAuthError as exc:
                raise MarketAPIError(exc.code, exc.message, status_code=exc.status_code) from exc
        return await _verify_with_core(token)

    # Explicit dev-only demo identity header (never enabled in production)
    if settings.demo_auth_enabled and not settings.is_production:
        if x_demo_user == "admin":
            return DEMO_USERS["demo-admin-token"]
        if x_demo_user == "user2":
            return DEMO_USERS["demo-user-2-token"]
        if x_demo_user == "demo" or x_demo_user == "user1":
            return DEMO_USERS["demo-user-token"]

    raise MarketAPIError(
        "UNAUTHORIZED",
        "Authorization Bearer token is required.",
        status_code=401,
    )


async def get_optional_user(
    request: Request,
    authorization: Optional[str] = Header(default=None),
    x_demo_user: Optional[str] = Header(default=None, alias="X-Demo-User"),
) -> Optional[AuthenticatedUser]:
    """Optional auth dependency for dashboard / public read endpoints."""
    if not authorization and not x_demo_user:
        return None
    try:
        return await get_current_user(request=request, authorization=authorization, x_demo_user=x_demo_user)
    except MarketAPIError:
        return None


async def require_staff_user(
    user: AuthenticatedUser = Depends(get_current_user),
) -> AuthenticatedUser:
    if not user.has_role("admin", "staff"):
        raise MarketAPIError(
            "FORBIDDEN",
            "Staff or admin role is required for this endpoint.",
            status_code=403,
        )
    return user
