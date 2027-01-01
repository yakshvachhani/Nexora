"""Inter-service HTTP clients for Member 1 (Core), Member 3 (Market), and Member 4 (Learning).

Strict ownership rules:
- Validates auth via Member 1 GET /api/v1/core/auth/me (never trusts client user_id).
- Reads user profile from Member 1 GET /api/v1/core/profile.
- Reads stock facts from Member 3 GET /api/v1/market/stocks/{symbol}.
- Reads glossary definitions from Member 4 GET /api/v1/learning/glossary/{term}.
- Calls Member 4 POST /api/v1/learning/calculate/{type} without duplicating formulas.
- Temporary dev mocks live here ONLY when ALLOW_CROSS_SERVICE_MOCKS=true and are
  explicitly labeled `is_mock: true`.
"""

from __future__ import annotations

import logging
from typing import Any, Dict, Optional

import httpx
from fastapi import Depends, Header, Request

from backend.config import get_settings
from backend.schemas.common import AppError
from backend.schemas.ai_schemas import UserProfile, VerifiedUser
from backend.services.supabase_auth import (
    SupabaseAuthError,
    SupabaseIdentity,
    extract_bearer_token,
    verify_supabase_jwt,
)

logger = logging.getLogger(__name__)


def _extract_bearer(authorization: Optional[str]) -> Optional[str]:
    if not authorization:
        return None
    parts = authorization.strip().split(" ", 1)
    if len(parts) == 2 and parts[0].lower() == "bearer" and parts[1].strip():
        return parts[1].strip()
    return None


def _identity_to_verified_user(identity: SupabaseIdentity) -> VerifiedUser:
    return VerifiedUser(
        id=identity.user_id,
        name=identity.name,
        roles=identity.roles,
        language=identity.language,
        is_demo_auth=False,
        auth_uid=identity.auth_uid,
        email=identity.email,
        auth_provider="supabase",
    )


async def verify_user_with_core(
    authorization: Optional[str],
    request: Optional[Request] = None,
) -> VerifiedUser:
    """Validate Bearer token via Supabase JWKS (when configured) or Member 1 Core."""
    settings = get_settings()
    token = _extract_bearer(authorization)

    if not token:
        if settings.allow_demo_auth and settings.app_env.lower() in {"development", "test"}:
            roles = [settings.demo_user_role]
            if settings.enable_admin_demo_role and "admin" not in roles:
                roles.append("admin")
            return VerifiedUser(
                id=settings.demo_user_id,
                name=settings.demo_user_name,
                roles=roles,
                language="en",
                is_demo_auth=True,
                auth_provider="demo",
            )
        raise AppError("UNAUTHORIZED", "Authentication Bearer token is required.", 401)

    if (
        settings.allow_demo_auth
        and settings.app_env.lower() in {"development", "test"}
        and token == "demo-local-token"
    ):
        return VerifiedUser(
            id=settings.demo_user_id,
            name=settings.demo_user_name,
            roles=[settings.demo_user_role] + (["admin"] if settings.enable_admin_demo_role else []),
            language="en",
            is_demo_auth=True,
            auth_provider="demo",
        )

    jwks_url = settings.effective_supabase_jwks_url
    if jwks_url:
        if request is not None:
            cached_err = getattr(request.state, "supabase_auth_error", None)
            if isinstance(cached_err, SupabaseAuthError):
                raise AppError(cached_err.code, cached_err.message, cached_err.status_code)
            cached_ident = getattr(request.state, "supabase_identity", None)
            if isinstance(cached_ident, SupabaseIdentity):
                return _identity_to_verified_user(cached_ident)
        try:
            identity = verify_supabase_jwt(
                token,
                jwks_url=jwks_url,
                audience=settings.supabase_jwt_audience,
                issuer=settings.effective_supabase_issuer,
                cache_ttl_seconds=settings.supabase_jwks_cache_ttl_seconds,
                default_role="user",
            )
            return _identity_to_verified_user(identity)
        except SupabaseAuthError as exc:
            raise AppError(exc.code, exc.message, exc.status_code) from exc

    url = f"{settings.core_api_base.rstrip('/')}/auth/me"
    try:
        async with httpx.AsyncClient(timeout=5.0) as client:
            resp = await client.get(url, headers={"Authorization": f"Bearer {token}"})
        if resp.status_code in {401, 403}:
            raise AppError("UNAUTHORIZED", "Invalid or expired access token.", 401)
        resp.raise_for_status()
        body = resp.json()
        data = body.get("data") if isinstance(body, dict) and "data" in body else body
        if not isinstance(data, dict) or "id" not in data:
            raise AppError("AUTH_INVALID_RESPONSE", "Unexpected response from Core auth service.", 502)
        return VerifiedUser(
            id=int(data["id"]),
            name=str(data.get("name", "SmartMoney User")),
            roles=list(data.get("roles") or ["user"]),
            language=str(data.get("language") or "en"),
            is_demo_auth=False,
            auth_provider="core",
        )
    except AppError:
        raise
    except Exception as exc:
        logger.warning("Core auth verification unavailable: %s", exc)
        raise AppError("AUTH_SERVICE_UNAVAILABLE", "Unable to verify authentication with Core service.", 503)


async def get_current_user(
    request: Request,
    authorization: Optional[str] = Header(default=None),
) -> VerifiedUser:
    return await verify_user_with_core(authorization, request=request)


async def get_optional_user(
    request: Request,
    authorization: Optional[str] = Header(default=None),
) -> Optional[VerifiedUser]:
    token = extract_bearer_token(authorization)
    settings = get_settings()
    if not token and not (settings.allow_demo_auth and settings.app_env.lower() in {"development", "test"}):
        return None
    try:
        return await verify_user_with_core(authorization, request=request)
    except AppError:
        return None


async def require_admin_user(
    user: VerifiedUser = Depends(get_current_user),
) -> VerifiedUser:
    if not user.is_admin:
        raise AppError("FORBIDDEN", "Staff or administrator privileges are required.", 403)
    return user


async def fetch_user_profile(authorization: Optional[str], fallback_user: VerifiedUser) -> tuple[UserProfile, bool]:
    """Fetch shared user profile from Member 1 GET /api/v1/core/profile.

    Returns (profile, is_mock).
    """
    settings = get_settings()
    token = _extract_bearer(authorization)
    if token and not fallback_user.is_demo_auth and fallback_user.auth_provider == "core":
        url = f"{settings.core_api_base.rstrip('/')}/profile"
        try:
            async with httpx.AsyncClient(timeout=5.0) as client:
                resp = await client.get(url, headers={"Authorization": f"Bearer {token}"})
            resp.raise_for_status()
            body = resp.json()
            data = body.get("data") if isinstance(body, dict) else {}
            if isinstance(data, dict):
                return UserProfile(
                    id=int(data.get("id", fallback_user.id)),
                    name=str(data.get("name", fallback_user.name)),
                    language=str(data.get("language", fallback_user.language)),
                    occupation=data.get("occupation"),
                    income_range=data.get("income_range"),
                    knowledge_level=str(data.get("knowledge_level") or "beginner"),
                    risk_preference=str(data.get("risk_preference") or "moderate"),
                    industry=data.get("industry"),
                    city=data.get("city"),
                    interests=list(data.get("interests") or []),
                    loans=list(data.get("loans") or []),
                    financial_goals=list(data.get("financial_goals") or []),
                    personalization_enabled=bool(data.get("personalization_enabled", True)),
                ), False
        except Exception as exc:
            logger.warning("Core profile unavailable: %s", exc)

    # Explicit temporary development profile fixture
    return UserProfile(
        id=fallback_user.id,
        name=fallback_user.name,
        language=fallback_user.language,
        occupation="salaried",
        income_range="50000_75000",
        knowledge_level="beginner",
        risk_preference="moderate",
        industry="technology",
        city="Surat",
        interests=["stocks", "banking", "interest_rates"],
        loans=["home"],
        financial_goals=["retirement"],
        personalization_enabled=True,
    ), True


async def fetch_stock_facts(symbol: str, authorization: Optional[str] = None) -> Dict[str, Any]:
    """Retrieve company facts from Member 3 GET /api/v1/market/stocks/{symbol}."""
    settings = get_settings()
    clean_symbol = symbol.strip().upper()
    url = f"{settings.market_api_base.rstrip('/')}/stocks/{clean_symbol}"
    headers: Dict[str, str] = {}
    token = _extract_bearer(authorization)
    if token:
        headers["Authorization"] = f"Bearer {token}"

    try:
        async with httpx.AsyncClient(timeout=5.0) as client:
            resp = await client.get(url, headers=headers)
        resp.raise_for_status()
        body = resp.json()
        data = body.get("data") if isinstance(body, dict) and "data" in body else body
        if isinstance(data, dict):
            return {"available": True, "is_mock": False, "source": "member3-market", "data": data}
    except Exception as exc:
        logger.info("Member 3 stock endpoint unavailable for %s: %s", clean_symbol, exc)

    return {
        "available": False,
        "is_mock": True,
        "source": "unavailable",
        "data": None,
        "note": f"Market service (Member 3) is currently unreachable for {clean_symbol}. No live quote is invented.",
    }


async def fetch_glossary_term(term: str, language: str = "en") -> Dict[str, Any]:
    """Retrieve glossary explanation from Member 4 GET /api/v1/learning/glossary/{term}."""
    settings = get_settings()
    url = f"{settings.learning_api_base.rstrip('/')}/glossary/{term.strip().lower()}"
    try:
        async with httpx.AsyncClient(timeout=4.0) as client:
            resp = await client.get(url, params={"language": language})
        resp.raise_for_status()
        body = resp.json()
        data = body.get("data") if isinstance(body, dict) and "data" in body else body
        return {"available": True, "is_mock": False, "source": "member4-learning", "data": data}
    except Exception as exc:
        logger.info("Member 4 glossary unavailable for %s: %s", term, exc)
        return {"available": False, "is_mock": True, "source": "unavailable", "data": None}


async def call_learning_calculator(
    calc_type: str,
    payload: Dict[str, Any],
    authorization: Optional[str] = None,
) -> Dict[str, Any]:
    """Proxy calculation to Member 4 POST /api/v1/learning/calculate/{calc_type}.

    NOTE: Member 2 does NOT duplicate Member 4 financial formulas in production.
    If Member 4 is offline and ALLOW_CROSS_SERVICE_MOCKS=true, ONLY clearly marked
    contract-matching fixture outputs are returned for the documented demo inputs.
    """
    settings = get_settings()
    allowed = {"emi", "expense-impact", "inflation", "budget"}
    if calc_type not in allowed:
        raise AppError("VALIDATION_ERROR", f"Unsupported calculator type: {calc_type}", 422)

    url = f"{settings.learning_api_base.rstrip('/')}/calculate/{calc_type}"
    headers: Dict[str, str] = {}
    token = _extract_bearer(authorization)
    if token:
        headers["Authorization"] = f"Bearer {token}"

    try:
        async with httpx.AsyncClient(timeout=5.0) as client:
            resp = await client.post(url, json=payload, headers=headers)
        resp.raise_for_status()
        body = resp.json()
        data = body.get("data") if isinstance(body, dict) and "data" in body else body
        return {"available": True, "is_mock": False, "source": "member4-learning", "result": data}
    except Exception as exc:
        logger.warning("Member 4 calculator (%s) unavailable: %s", calc_type, exc)
        if not settings.allow_cross_service_mocks:
            return {
                "available": False,
                "is_mock": False,
                "source": "unavailable",
                "result": None,
                "note": "Member 4 calculation service is offline. Formula calculation is owned by Member 4.",
            }

        # Marked development fixtures strictly for offline contract testing (NOT a production formula engine)
        fixture = _offline_demo_fixture(calc_type, payload)
        if fixture is None:
            return {
                "available": False,
                "is_mock": True,
                "source": "unavailable",
                "result": None,
                "note": "Member 4 calculation service is offline and no matching dev fixture exists for these inputs.",
            }
        return {
            "available": False,
            "is_mock": True,
            "source": "member2-dev-fixture",
            "result": fixture,
            "note": "Development fixture shown because Member 4 (:8003) is offline. Start Member 4 for authoritative calculations.",
        }


def _offline_demo_fixture(calc_type: str, payload: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    """Precomputed static contract fixtures ONLY for documented demo scenarios."""
    if calc_type == "expense-impact":
        expense = payload.get("monthly_expense")
        pct = payload.get("percentage_change")
        if expense == 4000 and pct == 5:
            return {
                "previous_expense": 4000,
                "new_expense": 4200,
                "monthly_difference": 200,
                "annual_difference": 2400,
                "_fixture": True,
            }
        if expense == 4000 and pct == 10:
            return {
                "previous_expense": 4000,
                "new_expense": 4400,
                "monthly_difference": 400,
                "annual_difference": 4800,
                "_fixture": True,
            }
        if expense == 4000 and pct == 15:
            return {
                "previous_expense": 4000,
                "new_expense": 4600,
                "monthly_difference": 600,
                "annual_difference": 7200,
                "_fixture": True,
            }
    if calc_type == "emi":
        if (
            payload.get("principal") == 500000
            and payload.get("annual_rate") == 8.5
            and payload.get("months") == 60
            and payload.get("rate_change") == 0.25
        ):
            return {
                "previous_emi": 10258.27,
                "new_emi": 10318.62,
                "monthly_difference": 60.35,
                "annual_difference": 724.20,
                "previous_total_interest": 115496.05,
                "new_total_interest": 119117.16,
                "assumptions": "Static offline demo fixture for ₹5,00,000 over 60 months (8.50% → 8.75%). Connect Member 4 for live calculation.",
                "_fixture": True,
            }
    return None
