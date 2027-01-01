"""Shared Supabase JWKS JWT verification and FastAPI authentication middleware helper."""

from __future__ import annotations

import hashlib
import threading
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Tuple

import jwt
from fastapi import Request
from jwt import PyJWKClient
from starlette.middleware.base import BaseHTTPMiddleware

_JWKS_LOCK = threading.Lock()
_JWKS_CLIENTS: Dict[Tuple[str, int], PyJWKClient] = {}
_ALLOWED_ALGORITHMS = ["ES256", "RS256", "EdDSA"]
_SUPPORTED_LANGUAGES = {"en", "hi", "gu"}


class SupabaseAuthError(Exception):
    """Raised when Supabase JWT verification fails."""

    def __init__(self, code: str, message: str, status_code: int = 401) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.status_code = status_code


@dataclass(frozen=True)
class SupabaseIdentity:
    """Verified identity extracted from a Supabase Auth JWT."""

    user_id: int
    auth_uid: str
    name: str
    email: Optional[str]
    roles: List[str] = field(default_factory=list)
    language: str = "en"
    claims: Dict[str, Any] = field(default_factory=dict)


def extract_bearer_token(authorization: Optional[str]) -> Optional[str]:
    """Extract raw Bearer token from an Authorization header value."""
    if not authorization:
        return None
    parts = authorization.strip().split(" ", 1)
    if len(parts) == 2 and parts[0].lower() == "bearer" and parts[1].strip():
        return parts[1].strip()
    return None


def supabase_sub_to_int(sub: str) -> int:
    """Deterministically map a Supabase UUID `sub` to a positive 31-bit SQL INT."""
    cleaned = (sub or "").strip()
    if cleaned.isdigit():
        numeric = int(cleaned)
        if 1 <= numeric <= 2_147_483_647:
            return numeric
    digest = hashlib.sha256(cleaned.encode("utf-8")).digest()
    mapped = int.from_bytes(digest[:4], "big") & 0x7FFFFFFF
    return mapped or 1


def _get_jwks_client(jwks_url: str, cache_ttl_seconds: int) -> PyJWKClient:
    ttl = max(60, int(cache_ttl_seconds or 3600))
    key = (jwks_url, ttl)
    with _JWKS_LOCK:
        client = _JWKS_CLIENTS.get(key)
        if client is None:
            client = PyJWKClient(
                jwks_url,
                cache_jwk_set=True,
                lifespan=ttl,
                timeout=5,
                headers={"Accept": "application/json"},
            )
            _JWKS_CLIENTS[key] = client
        return client


def clear_jwks_cache() -> None:
    """Clear cached PyJWKClient instances (primarily for tests)."""
    with _JWKS_LOCK:
        _JWKS_CLIENTS.clear()


def verify_supabase_jwt(
    token: str,
    *,
    jwks_url: str,
    audience: Optional[str] = "authenticated",
    issuer: Optional[str] = None,
    cache_ttl_seconds: int = 3600,
    default_role: str = "user",
) -> SupabaseIdentity:
    """Verify a Supabase Auth JWT against SUPABASE_JWKS_URL and return SupabaseIdentity."""
    if not token or not token.strip():
        raise SupabaseAuthError("UNAUTHORIZED", "Missing authentication Bearer token.", 401)
    if not jwks_url:
        raise SupabaseAuthError(
            "AUTH_CONFIG_ERROR",
            "SUPABASE_JWKS_URL is not configured.",
            503,
        )

    client = _get_jwks_client(jwks_url, cache_ttl_seconds)
    try:
        signing_key = client.get_signing_key_from_jwt(token)
    except jwt.PyJWKClientConnectionError as exc:
        raise SupabaseAuthError(
            "AUTH_SERVICE_UNAVAILABLE",
            f"Unable to reach Supabase JWKS endpoint: {exc}",
            503,
        ) from exc
    except jwt.PyJWKClientError as exc:
        raise SupabaseAuthError(
            "INVALID_TOKEN",
            f"Invalid token signing key: {exc}",
            401,
        ) from exc
    except jwt.InvalidTokenError as exc:
        raise SupabaseAuthError("INVALID_TOKEN", "Malformed authentication token.", 401) from exc

    decode_options: Dict[str, Any] = {
        "require": ["exp", "sub"],
        "verify_signature": True,
        "verify_exp": True,
        "verify_aud": bool(audience and audience.strip()),
        "verify_iss": bool(issuer and issuer.strip()),
    }
    try:
        payload = jwt.decode(
            token,
            signing_key.key,
            algorithms=_ALLOWED_ALGORITHMS,
            audience=audience.strip() if audience and audience.strip() else None,
            issuer=issuer.strip() if issuer and issuer.strip() else None,
            options=decode_options,
        )
    except jwt.ExpiredSignatureError as exc:
        raise SupabaseAuthError("TOKEN_EXPIRED", "Authentication token has expired.", 401) from exc
    except (jwt.InvalidAudienceError, jwt.InvalidIssuerError, jwt.InvalidSignatureError) as exc:
        raise SupabaseAuthError("INVALID_TOKEN", "Authentication token failed validation.", 401) from exc
    except jwt.InvalidTokenError as exc:
        raise SupabaseAuthError("INVALID_TOKEN", "Invalid authentication token.", 401) from exc

    sub = str(payload.get("sub") or "").strip()
    if not sub:
        raise SupabaseAuthError("INVALID_TOKEN", "Authentication token is missing subject claim.", 401)

    app_meta = payload.get("app_metadata")
    if not isinstance(app_meta, dict):
        app_meta = {}
    user_meta = payload.get("user_metadata")
    if not isinstance(user_meta, dict):
        user_meta = {}

    # Preserve optional integer user_id mapping from app_metadata if provided; else deterministic hash.
    explicit_id = app_meta.get("user_id")
    if isinstance(explicit_id, int) and not isinstance(explicit_id, bool) and 1 <= explicit_id <= 2_147_483_647:
        numeric_id = explicit_id
    else:
        numeric_id = supabase_sub_to_int(sub)

    # Read roles strictly from admin-controlled app_metadata (never elevate Supabase's 'authenticated' RLS role).
    raw_roles = app_meta.get("roles")
    if isinstance(raw_roles, list) and raw_roles:
        roles = [str(r).strip().lower() for r in raw_roles if str(r).strip()]
    elif isinstance(app_meta.get("role"), str) and app_meta["role"].strip():
        roles = [app_meta["role"].strip().lower()]
    else:
        roles = [default_role]

    email = payload.get("email")
    email_str = str(email).strip() if isinstance(email, str) and email.strip() else None

    raw_name = (
        user_meta.get("full_name")
        or user_meta.get("name")
        or email_str
        or "SmartMoney User"
    )
    raw_lang = str(user_meta.get("language") or "en").strip().lower()
    language = raw_lang if raw_lang in _SUPPORTED_LANGUAGES else "en"

    return SupabaseIdentity(
        user_id=numeric_id,
        auth_uid=sub,
        name=str(raw_name),
        email=email_str,
        roles=roles,
        language=language,
        claims=payload,
    )


class SupabaseAuthMiddleware(BaseHTTPMiddleware):
    """Attach verified Supabase identity (or auth error) to request.state without blocking public routes."""

    def __init__(
        self,
        app,
        *,
        settings_getter,
        default_role: str = "user",
        demo_tokens: Optional[set[str]] = None,
        is_demo_enabled=None,
    ) -> None:
        super().__init__(app)
        self._settings_getter = settings_getter
        self._default_role = default_role
        self._demo_tokens = demo_tokens or set()
        self._is_demo_enabled = is_demo_enabled or (lambda _s: False)

    async def dispatch(self, request: Request, call_next):
        request.state.supabase_identity = None
        request.state.supabase_auth_error = None

        settings = self._settings_getter()
        jwks_url = settings.effective_supabase_jwks_url
        token = extract_bearer_token(request.headers.get("Authorization"))

        if token and jwks_url:
            if not (self._is_demo_enabled(settings) and token in self._demo_tokens):
                try:
                    request.state.supabase_identity = verify_supabase_jwt(
                        token,
                        jwks_url=jwks_url,
                        audience=settings.supabase_jwt_audience,
                        issuer=settings.effective_supabase_issuer,
                        cache_ttl_seconds=settings.supabase_jwks_cache_ttl_seconds,
                        default_role=self._default_role,
                    )
                except SupabaseAuthError as exc:
                    request.state.supabase_auth_error = exc

        return await call_next(request)
