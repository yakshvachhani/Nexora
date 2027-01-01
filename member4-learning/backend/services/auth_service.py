"""Authentication and Member 1 Core verification service."""

from dataclasses import dataclass
from typing import Any, Dict, List, Optional

import httpx
from fastapi import Depends, Header, HTTPException, Request

from backend.config import Settings, get_settings
from backend.services.supabase_auth import (
    SupabaseAuthError,
    SupabaseIdentity,
    extract_bearer_token,
    verify_supabase_jwt,
)


@dataclass
class AuthenticatedUser:
    """Verified user identity returned by Supabase Auth or Member 1 Core service."""

    id: int
    name: str
    roles: List[str]
    language: str = "en"
    raw_token: Optional[str] = None
    is_demo: bool = False
    auth_uid: Optional[str] = None
    email: Optional[str] = None
    auth_provider: str = "core"


def _extract_bearer(authorization: Optional[str]) -> Optional[str]:
    if not authorization:
        return None
    parts = authorization.strip().split(" ", 1)
    if len(parts) == 2 and parts[0].lower() == "bearer" and parts[1].strip():
        return parts[1].strip()
    return None


async def verify_token_with_core(token: str, settings: Settings) -> AuthenticatedUser:
    """Validate Bearer token against Member 1 GET /api/v1/core/auth/me."""
    url = f"{settings.core_api_base.rstrip('/')}/auth/me"
    try:
        async with httpx.AsyncClient(timeout=settings.service_timeout_seconds) as client:
            resp = await client.get(url, headers={"Authorization": f"Bearer {token}"})
    except httpx.HTTPError as exc:
        raise HTTPException(
            status_code=401,
            detail={
                "code": "AUTH_VERIFICATION_UNAVAILABLE",
                "message": f"Unable to verify token with Core authentication service: {exc}",
            },
        ) from exc

    if resp.status_code != 200:
        raise HTTPException(
            status_code=401,
            detail={
                "code": "UNAUTHORIZED",
                "message": "Authentication token rejected by Core service.",
            },
        )

    payload = resp.json()
    data = payload.get("data") if isinstance(payload, dict) else None
    if not isinstance(data, dict) or "id" not in data:
        raise HTTPException(
            status_code=401,
            detail={
                "code": "INVALID_AUTH_PAYLOAD",
                "message": "Core auth response did not include user identity.",
            },
        )

    roles = data.get("roles") or ["learner"]
    if isinstance(roles, str):
        roles = [roles]

    return AuthenticatedUser(
        id=int(data["id"]),
        name=str(data.get("name") or "Learner"),
        roles=[str(r).lower() for r in roles],
        language=str(data.get("language") or "en"),
        raw_token=token,
        is_demo=False,
    )


def _identity_to_auth_user(identity: SupabaseIdentity, token: str) -> AuthenticatedUser:
    return AuthenticatedUser(
        id=identity.user_id,
        name=identity.name,
        roles=identity.roles,
        language=identity.language,
        raw_token=token,
        is_demo=False,
        auth_uid=identity.auth_uid,
        email=identity.email,
        auth_provider="supabase",
    )


async def get_current_user(
    request: Request,
    authorization: Optional[str] = Header(default=None),
    settings: Settings = Depends(get_settings),
) -> AuthenticatedUser:
    """FastAPI dependency enforcing verified authentication on protected routes."""
    token = extract_bearer_token(authorization)

    if settings.demo_auth_mode and (token is None or token == "demo-token"):
        demo_id_hdr = request.headers.get("X-Demo-User-Id")
        demo_roles_hdr = request.headers.get("X-Demo-User-Roles")
        user_id = int(demo_id_hdr) if demo_id_hdr and demo_id_hdr.isdigit() else settings.demo_user_id
        roles = (
            [r.strip().lower() for r in demo_roles_hdr.split(",") if r.strip()]
            if demo_roles_hdr
            else [r.lower() for r in settings.demo_roles_list]
        )
        return AuthenticatedUser(
            id=user_id,
            name=settings.demo_user_name,
            roles=roles,
            language="en",
            raw_token=token or "demo-token",
            is_demo=True,
            auth_provider="demo",
        )

    if not token:
        raise HTTPException(
            status_code=401,
            detail={
                "code": "UNAUTHORIZED",
                "message": "Missing Authorization Bearer token.",
            },
        )

    jwks_url = settings.effective_supabase_jwks_url
    if jwks_url:
        cached_err = getattr(request.state, "supabase_auth_error", None)
        if isinstance(cached_err, SupabaseAuthError):
            raise HTTPException(
                status_code=cached_err.status_code,
                detail={"code": cached_err.code, "message": cached_err.message},
            )
        cached_ident = getattr(request.state, "supabase_identity", None)
        if isinstance(cached_ident, SupabaseIdentity):
            return _identity_to_auth_user(cached_ident, token)
        try:
            identity = verify_supabase_jwt(
                token,
                jwks_url=jwks_url,
                audience=settings.supabase_jwt_audience,
                issuer=settings.effective_supabase_issuer,
                cache_ttl_seconds=settings.supabase_jwks_cache_ttl_seconds,
                default_role="learner",
            )
            return _identity_to_auth_user(identity, token)
        except SupabaseAuthError as exc:
            raise HTTPException(
                status_code=exc.status_code,
                detail={"code": exc.code, "message": exc.message},
            ) from exc

    return await verify_token_with_core(token, settings)


async def get_optional_user(
    request: Request,
    authorization: Optional[str] = Header(default=None),
    settings: Settings = Depends(get_settings),
) -> Optional[AuthenticatedUser]:
    """Resolve authenticated user when present; returns None for anonymous public reads."""
    token = _extract_bearer(authorization)
    if not token and not settings.demo_auth_mode:
        return None
    try:
        return await get_current_user(request, authorization, settings)
    except HTTPException:
        if token:
            raise
        return None


async def require_staff_user(
    user: AuthenticatedUser = Depends(get_current_user),
) -> AuthenticatedUser:
    """Ensure the authenticated user has admin or staff role."""
    if not any(r in ("admin", "staff", "reviewer") for r in user.roles):
        raise HTTPException(
            status_code=403,
            detail={
                "code": "FORBIDDEN",
                "message": "Staff or admin privileges are required for this action.",
            },
        )
    return user


async def fetch_core_profile(
    user: Optional[AuthenticatedUser], settings: Settings
) -> Optional[Dict[str, Any]]:
    """Fetch shared user profile from Member 1 GET /api/v1/core/profile with safe fallback."""
    if user is None or not user.raw_token or user.is_demo or user.auth_provider == "supabase":
        return {
            "id": user.id if user else 1,
            "name": user.name if user else "Demo User",
            "language": user.language if user else "en",
            "occupation": "salaried",
            "income_range": "50000_75000",
            "knowledge_level": "beginner",
            "risk_preference": "moderate",
            "interests": ["stocks", "banking", "personal_finance"],
            "loans": ["home"],
            "financial_goals": ["retirement"],
            "demo_fallback": True if (user is None or user.is_demo) else False,
        }
    url = f"{settings.core_api_base.rstrip('/')}/profile"
    try:
        async with httpx.AsyncClient(timeout=settings.service_timeout_seconds) as client:
            resp = await client.get(url, headers={"Authorization": f"Bearer {user.raw_token}"})
        if resp.status_code == 200:
            body = resp.json()
            return body.get("data") if isinstance(body, dict) else None
    except httpx.HTTPError:
        return None
    return None
