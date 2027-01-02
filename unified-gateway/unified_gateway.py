"""Supabase-Linked Unified Gateway & Auth/Profile Service (Port 8000)."""

import os
import secrets
import sqlite3
from pathlib import Path
from typing import Any, Dict, List, Optional

import httpx
from dotenv import load_dotenv
from fastapi import FastAPI, Header, HTTPException, Request, Response
from fastapi.responses import HTMLResponse, JSONResponse
from pydantic import BaseModel, Field

SCRATCH_DIR = Path(__file__).resolve().parent
load_dotenv(SCRATCH_DIR / ".env.gateway")

SUPABASE_URL = os.environ.get("SUPABASE_URL", "").rstrip("/")
SUPABASE_PUBLISHABLE_KEY = os.environ.get("SUPABASE_PUBLISHABLE_KEY", "")
SUPABASE_SECRET_KEY = os.environ.get("SUPABASE_SECRET_KEY", "")

DB_PATH = SCRATCH_DIR / "gateway_users.db"
SHELL_PATH = SCRATCH_DIR / "unified_shell.html"

UPSTREAMS = {
    "ai": "http://127.0.0.1:8001",
    "market": "http://127.0.0.1:8002",
    "learning": "http://127.0.0.1:8003",
}


def _get_conn() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def _init_map_db() -> None:
    with _get_conn() as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS supabase_user_ids (
                int_id INTEGER PRIMARY KEY AUTOINCREMENT,
                supabase_uid TEXT UNIQUE NOT NULL,
                email TEXT NOT NULL
            )
            """
        )
        # Ensure AUTOINCREMENT starts cleanly at 1000+ for regular signups while 1 and 99 are reserved for demo/admin
        existing = conn.execute("SELECT 1 FROM sqlite_sequence WHERE name='supabase_user_ids'").fetchone()
        if existing is None:
            conn.execute("INSERT OR IGNORE INTO supabase_user_ids (int_id, supabase_uid, email) VALUES (1000, '__seed_floor__', '__seed__')")
            conn.execute("DELETE FROM supabase_user_ids WHERE supabase_uid = '__seed_floor__'")
        conn.commit()


_init_map_db()


def _map_supabase_uid_to_int(supabase_uid: str, email: str) -> int:
    clean_email = (email or "").strip().lower()
    with _get_conn() as conn:
        row = conn.execute("SELECT int_id FROM supabase_user_ids WHERE supabase_uid = ?", (supabase_uid,)).fetchone()
        if row is not None:
            return int(row["int_id"])
        if clean_email == "demo@smartmoney.in":
            conn.execute(
                "INSERT OR REPLACE INTO supabase_user_ids (int_id, supabase_uid, email) VALUES (1, ?, ?)",
                (supabase_uid, clean_email),
            )
            conn.commit()
            return 1
        if clean_email == "admin@smartmoney.in":
            conn.execute(
                "INSERT OR REPLACE INTO supabase_user_ids (int_id, supabase_uid, email) VALUES (99, ?, ?)",
                (supabase_uid, clean_email),
            )
            conn.commit()
            return 99
        cur = conn.execute(
            "INSERT INTO supabase_user_ids (supabase_uid, email) VALUES (?, ?)",
            (supabase_uid, clean_email),
        )
        conn.commit()
        return int(cur.lastrowid)


def _admin_headers() -> Dict[str, str]:
    return {
        "apikey": SUPABASE_SECRET_KEY,
        "Authorization": f"Bearer {SUPABASE_SECRET_KEY}",
        "Content-Type": "application/json",
    }


def _public_headers(user_token: Optional[str] = None) -> Dict[str, str]:
    headers = {
        "apikey": SUPABASE_PUBLISHABLE_KEY,
        "Content-Type": "application/json",
    }
    if user_token:
        headers["Authorization"] = f"Bearer {user_token}"
    return headers


def _sb_user_to_profile(sb_user: Dict[str, Any]) -> Dict[str, Any]:
    uid = str(sb_user.get("id", ""))
    email = str(sb_user.get("email", ""))
    meta = sb_user.get("user_metadata") or {}
    app_meta = sb_user.get("app_metadata") or {}
    int_id = _map_supabase_uid_to_int(uid, email)

    default_roles = ["admin", "staff", "user", "learner"] if email == "admin@smartmoney.in" else ["user", "learner"]
    roles = meta.get("roles") or default_roles

    return {
        "id": int_id,
        "supabase_uid": uid,
        "email": email,
        "name": meta.get("name") or meta.get("full_name") or email.split("@")[0],
        "auth_provider": app_meta.get("provider") or meta.get("auth_provider") or "email",
        "roles": roles,
        "language": meta.get("language") or "en",
        "occupation": meta.get("occupation") or "salaried",
        "income_range": meta.get("income_range") or "50000_75000",
        "knowledge_level": meta.get("knowledge_level") or ("advanced" if int_id == 99 else "beginner"),
        "risk_preference": meta.get("risk_preference") or "moderate",
        "industry": meta.get("industry") or "technology",
        "city": meta.get("city") or "Surat",
        "interests": meta.get("interests") or ["stocks", "banking"],
        "loans": meta.get("loans") or ["home"],
        "financial_goals": meta.get("financial_goals") or ["retirement"],
    }


async def _ensure_seed_supabase_users() -> None:
    """Ensure Demo Learner & Staff Admin accounts exist in Supabase Auth."""
    if not (SUPABASE_URL and SUPABASE_SECRET_KEY):
        return
    try:
        async with httpx.AsyncClient(timeout=10.0) as client:
            resp = await client.get(f"{SUPABASE_URL}/auth/v1/admin/users?per_page=100", headers=_admin_headers())
            if resp.status_code != 200:
                return
            existing_emails = {u.get("email", "").lower() for u in resp.json().get("users", [])}

            seeds = [
                (
                    "demo@smartmoney.in",
                    "Demo@1234",
                    {
                        "name": "Demo User",
                        "roles": ["user", "learner"],
                        "language": "en",
                        "occupation": "salaried",
                        "city": "Surat",
                        "knowledge_level": "beginner",
                    },
                ),
                (
                    "admin@smartmoney.in",
                    "Admin@1234",
                    {
                        "name": "Staff Admin",
                        "roles": ["admin", "staff", "user", "learner"],
                        "language": "en",
                        "occupation": "educator",
                        "city": "Mumbai",
                        "knowledge_level": "advanced",
                    },
                ),
            ]
            for email, pwd, meta in seeds:
                if email not in existing_emails:
                    r = await client.post(
                        f"{SUPABASE_URL}/auth/v1/admin/users",
                        headers=_admin_headers(),
                        json={"email": email, "password": pwd, "email_confirm": True, "user_metadata": meta},
                    )
                    if r.status_code in (200, 201):
                        _map_supabase_uid_to_int(r.json()["id"], email)
    except Exception:
        pass


class RegisterRequest(BaseModel):
    name: str = Field(..., min_length=2, max_length=120)
    email: str = Field(..., min_length=5, max_length=180)
    password: str = Field(..., min_length=6, max_length=128)
    language: str = Field("en", pattern="^(en|hi|gu)$")
    occupation: str = Field("salaried", max_length=64)
    city: str = Field("Surat", max_length=64)
    knowledge_level: str = Field("beginner", max_length=32)


class LoginRequest(BaseModel):
    email: str = Field(..., min_length=3, max_length=180)
    password: str = Field(..., min_length=1, max_length=128)


class GoogleDemoRequest(BaseModel):
    email: str = Field(..., min_length=5, max_length=180)
    name: str = Field(..., min_length=2, max_length=120)
    language: str = Field("en", pattern="^(en|hi|gu)$")


class ProfileUpdateRequest(BaseModel):
    name: Optional[str] = Field(None, min_length=2, max_length=120)
    language: Optional[str] = Field(None, pattern="^(en|hi|gu)$")
    occupation: Optional[str] = Field(None, max_length=64)
    income_range: Optional[str] = Field(None, max_length=64)
    knowledge_level: Optional[str] = Field(None, max_length=32)
    risk_preference: Optional[str] = Field(None, max_length=32)
    industry: Optional[str] = Field(None, max_length=64)
    city: Optional[str] = Field(None, max_length=64)
    interests: Optional[List[str]] = None
    loans: Optional[List[str]] = None
    financial_goals: Optional[List[str]] = None


async def _verify_supabase_token(authorization: Optional[str]) -> Dict[str, Any]:
    if not authorization or not authorization.lower().startswith("bearer "):
        raise HTTPException(status_code=401, detail={"code": "UNAUTHORIZED", "message": "Missing Bearer token."})
    token = authorization[7:].strip()
    try:
        async with httpx.AsyncClient(timeout=8.0) as client:
            resp = await client.get(f"{SUPABASE_URL}/auth/v1/user", headers=_public_headers(token))
    except httpx.HTTPError as exc:
        raise HTTPException(status_code=503, detail={"code": "SUPABASE_UNAVAILABLE", "message": str(exc)})
    if resp.status_code != 200:
        raise HTTPException(status_code=401, detail={"code": "UNAUTHORIZED", "message": "Invalid or expired Supabase session."})
    return resp.json()


app = FastAPI(title="SmartMoney Supabase-Connected Gateway (Port 8000)")


@app.on_event("startup")
async def _on_startup():
    await _ensure_seed_supabase_users()


@app.exception_handler(HTTPException)
async def _http_exc(_req: Request, exc: HTTPException):
    if isinstance(exc.detail, dict) and "code" in exc.detail:
        return JSONResponse(status_code=exc.status_code, content={"success": False, "error": exc.detail})
    return JSONResponse(status_code=exc.status_code, content={"success": False, "error": {"code": "HTTP_ERROR", "message": str(exc.detail)}})


@app.get("/health")
async def health():
    return {
        "success": True,
        "data": {
            "status": "ok",
            "service": "smartmoney-supabase-gateway",
            "port": 8000,
            "supabase_url": SUPABASE_URL,
        },
        "message": "Gateway healthy",
        "meta": {},
    }


@app.get("/api/v1/core/auth/config")
async def auth_config():
    google_enabled = False
    try:
        async with httpx.AsyncClient(timeout=5.0) as client:
            r = await client.get(f"{SUPABASE_URL}/auth/v1/settings", headers=_public_headers())
            if r.status_code == 200:
                google_enabled = bool(r.json().get("external", {}).get("google", False))
    except Exception:
        pass
    return {
        "success": True,
        "data": {
            "supabase_connected": bool(SUPABASE_URL and SUPABASE_PUBLISHABLE_KEY),
            "supabase_url": SUPABASE_URL,
            "supabase_google_enabled": google_enabled,
        },
        "message": "Supabase auth configuration loaded",
        "meta": {"demo": not google_enabled},
    }


@app.post("/api/v1/core/auth/register")
async def register(payload: RegisterRequest):
    email = payload.email.strip().lower()
    if "@" not in email:
        raise HTTPException(status_code=422, detail={"code": "VALIDATION_ERROR", "message": "Enter a valid email address."})

    meta = {
        "name": payload.name.strip(),
        "roles": ["user", "learner"],
        "language": payload.language,
        "occupation": payload.occupation,
        "city": payload.city,
        "knowledge_level": payload.knowledge_level,
    }
    async with httpx.AsyncClient(timeout=10.0) as client:
        # Create confirmed user via Supabase Admin API so demo users can sign in immediately
        cr = await client.post(
            f"{SUPABASE_URL}/auth/v1/admin/users",
            headers=_admin_headers(),
            json={"email": email, "password": payload.password, "email_confirm": True, "user_metadata": meta},
        )
        if cr.status_code not in (200, 201):
            err_msg = cr.json().get("msg") or cr.json().get("message") or "Registration failed."
            status = 409 if "already" in err_msg.lower() or "exists" in err_msg.lower() else cr.status_code
            raise HTTPException(status_code=status, detail={"code": "REGISTER_FAILED", "message": err_msg})

        # Sign in via Supabase Auth password grant to obtain a real Supabase JWT
        lr = await client.post(
            f"{SUPABASE_URL}/auth/v1/token?grant_type=password",
            headers=_public_headers(),
            json={"email": email, "password": payload.password},
        )
        if lr.status_code != 200:
            raise HTTPException(status_code=lr.status_code, detail={"code": "AUTH_ERROR", "message": "Account created but login token failed."})
        tok_data = lr.json()

    return {
        "success": True,
        "data": {"token": tok_data["access_token"], "user": _sb_user_to_profile(tok_data["user"])},
        "message": "Account created in Supabase",
        "meta": {},
    }


@app.post("/api/v1/core/auth/login")
async def login(payload: LoginRequest):
    email = payload.email.strip().lower()
    async with httpx.AsyncClient(timeout=10.0) as client:
        lr = await client.post(
            f"{SUPABASE_URL}/auth/v1/token?grant_type=password",
            headers=_public_headers(),
            json={"email": email, "password": payload.password},
        )
    if lr.status_code != 200:
        msg = lr.json().get("error_description") or lr.json().get("msg") or "Invalid email or password."
        raise HTTPException(status_code=401, detail={"code": "INVALID_CREDENTIALS", "message": msg})
    tok_data = lr.json()
    return {
        "success": True,
        "data": {"token": tok_data["access_token"], "user": _sb_user_to_profile(tok_data["user"])},
        "message": "Signed in with Supabase",
        "meta": {},
    }


@app.post("/api/v1/core/auth/google-demo")
async def google_demo_login(payload: GoogleDemoRequest):
    """Creates/signs in a Google-labeled demo user in Supabase Auth when Google OAuth provider is disabled."""
    email = payload.email.strip().lower()
    temp_pwd = f"SmG_{secrets.token_urlsafe(16)}!"

    async with httpx.AsyncClient(timeout=10.0) as client:
        list_resp = await client.get(f"{SUPABASE_URL}/auth/v1/admin/users?per_page=100", headers=_admin_headers())
        target = None
        if list_resp.status_code == 200:
            for u in list_resp.json().get("users", []):
                if (u.get("email") or "").lower() == email:
                    target = u
                    break

        created_new = False
        if target is None:
            created_new = True
            cr = await client.post(
                f"{SUPABASE_URL}/auth/v1/admin/users",
                headers=_admin_headers(),
                json={
                    "email": email,
                    "password": temp_pwd,
                    "email_confirm": True,
                    "user_metadata": {
                        "name": payload.name.strip(),
                        "language": payload.language,
                        "auth_provider": "google-demo",
                        "roles": ["user", "learner"],
                    },
                },
            )
            if cr.status_code not in (200, 201):
                raise HTTPException(status_code=400, detail={"code": "GOOGLE_DEMO_ERROR", "message": cr.text})
        else:
            await client.put(
                f"{SUPABASE_URL}/auth/v1/admin/users/{target['id']}",
                headers=_admin_headers(),
                json={"password": temp_pwd},
            )

        lr = await client.post(
            f"{SUPABASE_URL}/auth/v1/token?grant_type=password",
            headers=_public_headers(),
            json={"email": email, "password": temp_pwd},
        )
        if lr.status_code != 200:
            raise HTTPException(status_code=401, detail={"code": "GOOGLE_DEMO_LOGIN_FAILED", "message": lr.text})
        tok_data = lr.json()

    return {
        "success": True,
        "data": {
            "token": tok_data["access_token"],
            "user": _sb_user_to_profile(tok_data["user"]),
            "created_new_account": created_new,
        },
        "message": "Signed in via Demo Google Flow (backed by Supabase Auth)",
        "meta": {"demo": True},
    }


@app.post("/api/v1/core/auth/logout")
async def logout(authorization: Optional[str] = Header(default=None)):
    if authorization and authorization.lower().startswith("bearer "):
        token = authorization[7:].strip()
        try:
            async with httpx.AsyncClient(timeout=5.0) as client:
                await client.post(f"{SUPABASE_URL}/auth/v1/logout", headers=_public_headers(token))
        except Exception:
            pass
    return {"success": True, "data": {"logged_out": True}, "message": "Signed out", "meta": {}}


@app.get("/api/v1/core/auth/me")
async def core_auth_me(authorization: Optional[str] = Header(default=None)):
    sb_user = await _verify_supabase_token(authorization)
    prof = _sb_user_to_profile(sb_user)
    return {
        "success": True,
        "data": {
            "id": prof["id"],
            "name": prof["name"],
            "roles": prof["roles"],
            "language": prof["language"],
        },
        "message": "Supabase user verified",
        "meta": {},
    }


@app.get("/api/v1/core/profile")
async def get_profile(authorization: Optional[str] = Header(default=None)):
    sb_user = await _verify_supabase_token(authorization)
    return {"success": True, "data": _sb_user_to_profile(sb_user), "message": "Profile loaded from Supabase", "meta": {}}


@app.put("/api/v1/core/profile")
async def update_profile(payload: ProfileUpdateRequest, authorization: Optional[str] = Header(default=None)):
    sb_user = await _verify_supabase_token(authorization)
    token = authorization[7:].strip()
    existing_meta = dict(sb_user.get("user_metadata") or {})
    for field in ("name", "language", "occupation", "income_range", "knowledge_level", "risk_preference", "industry", "city", "interests", "loans", "financial_goals"):
        val = getattr(payload, field)
        if val is not None:
            existing_meta[field] = val

    async with httpx.AsyncClient(timeout=8.0) as client:
        ur = await client.put(
            f"{SUPABASE_URL}/auth/v1/user",
            headers=_public_headers(token),
            json={"data": existing_meta},
        )
    if ur.status_code != 200:
        raise HTTPException(status_code=ur.status_code, detail={"code": "PROFILE_UPDATE_FAILED", "message": ur.text})
    return {"success": True, "data": _sb_user_to_profile(ur.json()), "message": "Profile saved to Supabase", "meta": {}}


async def _proxy(request: Request, target_url: str) -> Response:
    body = await request.body()
    headers = {
        k: v
        for k, v in request.headers.items()
        if k.lower() not in {"host", "content-length", "connection"}
    }
    try:
        async with httpx.AsyncClient(timeout=60.0) as client:
            resp = await client.request(
                method=request.method,
                url=target_url,
                params=request.query_params,
                headers=headers,
                content=body,
            )
        excluded = {"content-encoding", "transfer-encoding", "content-length", "connection"}
        resp_headers = {k: v for k, v in resp.headers.items() if k.lower() not in excluded}
        return Response(content=resp.content, status_code=resp.status_code, headers=resp_headers)
    except httpx.HTTPError as exc:
        return JSONResponse(
            status_code=502,
            content={"success": False, "error": {"code": "UPSTREAM_UNAVAILABLE", "message": str(exc)}},
        )


@app.api_route("/api/v1/ai/{path:path}", methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"])
async def proxy_ai_api(path: str, request: Request):
    return await _proxy(request, f"{UPSTREAMS['ai']}/api/v1/ai/{path}")


@app.api_route("/api/v1/market/{path:path}", methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"])
async def proxy_market_api(path: str, request: Request):
    return await _proxy(request, f"{UPSTREAMS['market']}/api/v1/market/{path}")


@app.api_route("/api/v1/learning/{path:path}", methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"])
async def proxy_learning_api(path: str, request: Request):
    return await _proxy(request, f"{UPSTREAMS['learning']}/api/v1/learning/{path}")


@app.api_route("/modules/ai/{path:path}", methods=["GET"])
async def proxy_ai_fe(path: str, request: Request):
    return await _proxy(request, f"{UPSTREAMS['ai']}/frontend/{path}")


@app.api_route("/modules/market/{path:path}", methods=["GET"])
async def proxy_market_fe(path: str, request: Request):
    return await _proxy(request, f"{UPSTREAMS['market']}/frontend/{path}")


@app.api_route("/modules/learning/{path:path}", methods=["GET"])
async def proxy_learning_fe(path: str, request: Request):
    return await _proxy(request, f"{UPSTREAMS['learning']}/frontend/{path}")


@app.api_route("/api/{path:path}", methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"])
async def unknown_api_route(path: str):
    return JSONResponse(
        status_code=404,
        content={
            "success": False,
            "error": {
                "code": "API_NOT_FOUND",
                "message": f"Endpoint /api/{path} is not available on unified-gateway. Hard-refresh (Ctrl+Shift+R) to clear the cached old Member 1 UI.",
            },
        },
    )


@app.get("/{full_path:path}", response_class=HTMLResponse)
async def serve_spa_shell(full_path: str):
    return HTMLResponse(
        content=SHELL_PATH.read_text(encoding="utf-8"),
        headers={
            "Cache-Control": "no-store, no-cache, must-revalidate, max-age=0",
            "Pragma": "no-cache",
            "Expires": "0",
        },
    )
