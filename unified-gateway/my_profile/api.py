"""My Profile API.

Adds endpoints next to the existing GET/PUT /api/v1/core/profile, whose contract
other services depend on and which is left unchanged. Data lives in the same
Supabase Auth user_metadata; avatars live in a private Supabase Storage bucket.

Every endpoint acts only on the user identified by the verified bearer token.
No endpoint accepts a user id from the client.
"""

import base64
import re
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Awaitable, Callable, Dict, List, Literal, Optional

import httpx
from fastapi import APIRouter, Header, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, ConfigDict, Field, field_validator

STATIC_DIR = Path(__file__).resolve().parent / "static"
ASSETS = {"profile.js": "text/javascript", "profile.css": "text/css"}

AVATAR_BUCKET = "profile-avatars"
AVATAR_MAX_BYTES = 512 * 1024
PASSWORD_ATTEMPTS, PASSWORD_WINDOW_SECONDS = 5, 15 * 60
USERNAME_RE = re.compile(r"^[a-z0-9_]{3,30}$")
UID_RE = re.compile(r"^[A-Za-z0-9-]{1,64}$")

Sector = Literal[
    "it", "banking", "healthcare", "energy", "fmcg", "auto", "pharma",
    "metals", "realty", "telecom", "infrastructure", "media",
]
IncomeRange = Literal["below_25000", "25000_50000", "50000_75000", "75000_100000", "above_100000"]

TEXT_FIELDS = ("name", "username", "city", "country", "occupation")
PLAIN_FIELDS = TEXT_FIELDS + (
    "knowledge_level", "risk_preference", "investment_horizon",
    "preferred_market", "income_range",
)
NOTIFICATION_KEYS = ("market_movements", "watchlist_prices", "research_updates", "portfolio", "email")


class NotificationPrefs(BaseModel):
    # All five are required: Supabase replaces the nested object as a whole.
    model_config = ConfigDict(extra="forbid", strict=True)

    market_movements: bool
    watchlist_prices: bool
    research_updates: bool
    portfolio: bool
    email: bool


class ProfileDetailsUpdate(BaseModel):
    """Partial update. Omitted fields are untouched; null or "" clears a field."""

    model_config = ConfigDict(extra="forbid")

    name: Optional[str] = Field(None, max_length=80)
    username: Optional[str] = Field(None, max_length=30)
    city: Optional[str] = Field(None, max_length=64)
    country: Optional[str] = Field(None, max_length=56)
    occupation: Optional[str] = Field(None, max_length=64)
    knowledge_level: Optional[Literal["beginner", "intermediate", "advanced"]] = None
    risk_preference: Optional[Literal["conservative", "moderate", "aggressive"]] = None
    investment_horizon: Optional[Literal["short", "medium", "long"]] = None
    preferred_market: Optional[Literal["NSE", "BSE", "BOTH"]] = None
    preferred_sectors: Optional[List[Sector]] = Field(None, max_length=12)
    income_range: Optional[IncomeRange] = None
    notification_prefs: Optional[NotificationPrefs] = None

    @field_validator(*TEXT_FIELDS)
    @classmethod
    def _clean_text(cls, value: Optional[str]) -> Optional[str]:
        if value is None:
            return None
        value = value.strip()
        if any(ord(ch) < 32 for ch in value):
            raise ValueError("Control characters are not allowed.")
        return value

    @field_validator("username")
    @classmethod
    def _check_username(cls, value: Optional[str]) -> Optional[str]:
        if not value:
            return value
        value = value.lower()
        if not USERNAME_RE.match(value):
            raise ValueError("Use 3-30 characters: a-z, 0-9 or underscore.")
        return value


class PasswordChange(BaseModel):
    model_config = ConfigDict(extra="forbid")

    current_password: str = Field(..., min_length=1, max_length=128)
    # bcrypt, used by Supabase, reads at most 72 bytes.
    new_password: str = Field(..., min_length=8, max_length=72)


def _fail(status: int, code: str, message: str) -> HTTPException:
    return HTTPException(status_code=status, detail={"code": code, "message": message})


def _ok(data: Any, message: str) -> Dict[str, Any]:
    return {"success": True, "data": data, "message": message, "meta": {}}


def _image_type(blob: bytes) -> Optional[str]:
    if blob.startswith(b"\xff\xd8\xff"):
        return "image/jpeg"
    if blob.startswith(b"\x89PNG\r\n\x1a\n"):
        return "image/png"
    if blob[:4] == b"RIFF" and blob[8:12] == b"WEBP":
        return "image/webp"
    return None


def _details(sb_user: Dict[str, Any]) -> Dict[str, Any]:
    """The user's stored values only: no placeholder defaults."""
    meta = sb_user.get("user_metadata") or {}
    app_meta = sb_user.get("app_metadata") or {}
    email = str(sb_user.get("email") or "")

    providers = list(app_meta.get("providers") or [])
    if app_meta.get("provider") and app_meta["provider"] not in providers:
        providers.append(app_meta["provider"])
    demo_google = meta.get("auth_provider") == "google-demo"

    profile = {key: meta.get(key) or None for key in PLAIN_FIELDS}
    profile["name"] = meta.get("name") or meta.get("full_name") or None
    profile["preferred_sectors"] = list(meta.get("preferred_sectors") or [])
    stored_prefs = meta.get("notification_prefs") or {}
    profile["notification_prefs"] = {key: bool(stored_prefs.get(key, False)) for key in NOTIFICATION_KEYS}

    # app_metadata is server-controlled; user_metadata is not, so it is never
    # used to label an account as an administrator.
    app_roles = app_meta.get("roles") or []
    is_admin = "admin" in app_roles or app_meta.get("role") == "admin"

    provider_avatar = meta.get("avatar_url") or meta.get("picture")
    if not (isinstance(provider_avatar, str) and provider_avatar.startswith("https://")):
        provider_avatar = None

    return {
        "profile": profile,
        "account": {
            "email": email,
            "email_verified": bool(sb_user.get("email_confirmed_at") or sb_user.get("confirmed_at")),
            "account_type": "Administrator" if is_admin else "Investor",
            "created_at": sb_user.get("created_at"),
            "last_sign_in_at": sb_user.get("last_sign_in_at"),
        },
        "security": {
            "can_change_password": "email" in providers and not demo_google,
            "google_connected": "google" in providers,
            "demo_google": demo_google,
            "two_factor_enabled": any(f.get("status") == "verified" for f in sb_user.get("factors") or []),
        },
        "avatar": {"uploaded": bool(meta.get("avatar_uploaded_at")), "provider_url": provider_avatar},
    }


def create_profile_router(
    *,
    supabase_url: str,
    public_headers: Callable[..., Dict[str, str]],
    admin_headers: Callable[[], Dict[str, str]],
    verify_token: Callable[[Optional[str]], Awaitable[Dict[str, Any]]],
    to_shared_profile: Callable[[Dict[str, Any]], Dict[str, Any]],
    transport: Optional[httpx.AsyncBaseTransport] = None,
) -> APIRouter:
    """`transport` lets tests replace the network."""
    router = APIRouter()
    base = "/api/v1/core/profile"
    # Wrong-password timestamps per user. Per process; resets on restart.
    failed_checks: Dict[str, List[float]] = {}

    async def call(method: str, path: str, **kwargs: Any) -> httpx.Response:
        try:
            async with httpx.AsyncClient(timeout=10.0, transport=transport) as client:
                return await client.request(method, f"{supabase_url}{path}", **kwargs)
        except httpx.HTTPError:
            raise _fail(503, "SUPABASE_UNAVAILABLE", "The account service is unreachable. Please try again.")

    async def current(authorization: Optional[str]) -> tuple[Dict[str, Any], str]:
        sb_user = await verify_token(authorization)
        if not UID_RE.match(str(sb_user.get("id") or "")):
            raise _fail(401, "UNAUTHORIZED", "Invalid or expired session.")
        return sb_user, authorization[7:].strip()

    async def write_metadata(token: str, changes: Dict[str, Any]) -> Dict[str, Any]:
        # Supabase merges these keys into user_metadata; a null value removes a key.
        resp = await call("PUT", "/auth/v1/user", headers=public_headers(token), json={"data": changes})
        if resp.status_code != 200:
            raise _fail(resp.status_code, "PROFILE_UPDATE_FAILED", "Your changes could not be saved.")
        return resp.json()

    def storage_headers(content_type: str = "application/json") -> Dict[str, str]:
        return {**admin_headers(), "Content-Type": content_type}

    @router.get("/profile-assets/{name}", include_in_schema=False)
    async def asset(name: str):
        if name not in ASSETS:
            raise _fail(404, "NOT_FOUND", "Unknown asset.")
        return FileResponse(STATIC_DIR / name, media_type=ASSETS[name], headers={"Cache-Control": "no-cache"})

    @router.get(f"{base}/details")
    async def get_details(authorization: Optional[str] = Header(default=None)):
        sb_user, _ = await current(authorization)
        return _ok(_details(sb_user), "Profile loaded")

    @router.put(f"{base}/details")
    async def put_details(payload: ProfileDetailsUpdate, authorization: Optional[str] = Header(default=None)):
        sb_user, token = await current(authorization)
        changes = payload.model_dump(exclude_unset=True)
        if "name" in changes and len(changes["name"] or "") < 2:
            raise _fail(422, "VALIDATION_ERROR", "Full name must be at least 2 characters.")
        if "notification_prefs" in changes and changes["notification_prefs"] is None:
            del changes["notification_prefs"]
        if "preferred_sectors" in changes:
            changes["preferred_sectors"] = list(dict.fromkeys(changes["preferred_sectors"] or []))
        changes = {key: (None if value == "" else value) for key, value in changes.items()}
        if changes:
            sb_user = await write_metadata(token, changes)
        data = _details(sb_user)
        data["user"] = to_shared_profile(sb_user)
        return _ok(data, "Profile saved")

    @router.post(f"{base}/password")
    async def change_password(payload: PasswordChange, authorization: Optional[str] = Header(default=None)):
        sb_user, token = await current(authorization)
        if not _details(sb_user)["security"]["can_change_password"]:
            raise _fail(400, "PASSWORD_NOT_SUPPORTED", "This account signs in without a password.")
        if payload.new_password == payload.current_password:
            raise _fail(422, "VALIDATION_ERROR", "The new password must differ from the current one.")
        if len(payload.new_password.encode("utf-8")) > 72:
            raise _fail(422, "VALIDATION_ERROR", "The new password is too long.")

        now = time.monotonic()
        recent = [t for t in failed_checks.get(sb_user["id"], []) if now - t < PASSWORD_WINDOW_SECONDS]
        if len(recent) >= PASSWORD_ATTEMPTS:
            raise _fail(429, "RATE_LIMITED", "Too many attempts. Please wait 15 minutes.")

        check = await call(
            "POST", "/auth/v1/token?grant_type=password", headers=public_headers(),
            json={"email": sb_user.get("email"), "password": payload.current_password},
        )
        if check.status_code == 429:
            raise _fail(429, "RATE_LIMITED", "Too many attempts. Please wait and try again.")
        if check.status_code != 200:
            # Not 401: the caller's session is still valid.
            failed_checks[sb_user["id"]] = recent + [now]
            raise _fail(400, "WRONG_PASSWORD", "Your current password is incorrect.")

        # Update with the caller's own token so that this session survives the change.
        resp = await call("PUT", "/auth/v1/user", headers=public_headers(token), json={"password": payload.new_password})
        # Discard only the temporary session created by the check above.
        temp_token = check.json().get("access_token")
        if temp_token:
            await call("POST", "/auth/v1/logout?scope=local", headers=public_headers(temp_token))
        if resp.status_code != 200:
            body = resp.json()
            raise _fail(400, "PASSWORD_CHANGE_FAILED", body.get("msg") or body.get("message") or "Password was not changed.")
        return _ok({"changed": True}, "Password changed")

    @router.post(f"{base}/sessions/revoke-others")
    async def revoke_other_sessions(authorization: Optional[str] = Header(default=None)):
        _, token = await current(authorization)
        resp = await call("POST", "/auth/v1/logout?scope=others", headers=public_headers(token))
        if resp.status_code not in (200, 204):
            raise _fail(502, "REVOKE_FAILED", "Other sessions could not be signed out.")
        return _ok({"revoked": True}, "Other sessions signed out")

    @router.get(f"{base}/avatar")
    async def get_avatar(authorization: Optional[str] = Header(default=None)):
        sb_user, _ = await current(authorization)
        if not (sb_user.get("user_metadata") or {}).get("avatar_uploaded_at"):
            return _ok({"data_url": None}, "No avatar")
        resp = await call("GET", f"/storage/v1/object/{AVATAR_BUCKET}/{sb_user['id']}", headers=storage_headers())
        kind = _image_type(resp.content) if resp.status_code == 200 else None
        if not kind:
            return _ok({"data_url": None}, "Avatar unavailable")
        encoded = base64.b64encode(resp.content).decode("ascii")
        return _ok({"data_url": f"data:{kind};base64,{encoded}"}, "Avatar loaded")

    @router.put(f"{base}/avatar")
    async def put_avatar(request: Request, authorization: Optional[str] = Header(default=None)):
        sb_user, token = await current(authorization)
        blob = bytearray()
        async for chunk in request.stream():
            blob.extend(chunk)
            if len(blob) > AVATAR_MAX_BYTES:
                raise _fail(413, "AVATAR_TOO_LARGE", "The image must be 512 KB or smaller.")
        kind = _image_type(bytes(blob))
        if not kind:
            raise _fail(415, "AVATAR_BAD_TYPE", "Upload a JPEG, PNG or WebP image.")

        path = f"/storage/v1/object/{AVATAR_BUCKET}/{sb_user['id']}"
        headers = {**storage_headers(kind), "x-upsert": "true"}
        resp = await call("POST", path, headers=headers, content=bytes(blob))
        if resp.status_code not in (200, 201) and "bucket not found" in resp.text.lower():
            await call(
                "POST", "/storage/v1/bucket", headers=storage_headers(),
                json={"id": AVATAR_BUCKET, "name": AVATAR_BUCKET, "public": False},
            )
            resp = await call("POST", path, headers=headers, content=bytes(blob))
        if resp.status_code not in (200, 201):
            raise _fail(502, "AVATAR_UPLOAD_FAILED", "The photo could not be stored.")
        await write_metadata(token, {"avatar_uploaded_at": datetime.now(timezone.utc).isoformat()})
        return _ok({"uploaded": True}, "Photo updated")

    @router.delete(f"{base}/avatar")
    async def delete_avatar(authorization: Optional[str] = Header(default=None)):
        sb_user, token = await current(authorization)
        resp = await call("DELETE", f"/storage/v1/object/{AVATAR_BUCKET}/{sb_user['id']}", headers=storage_headers())
        if resp.status_code not in (200, 204) and "not found" not in resp.text.lower():
            raise _fail(502, "AVATAR_DELETE_FAILED", "The photo could not be removed.")
        await write_metadata(token, {"avatar_uploaded_at": None})
        return _ok({"uploaded": False}, "Photo removed")

    return router
