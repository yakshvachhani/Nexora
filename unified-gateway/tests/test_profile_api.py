"""My Profile API tests. Supabase is replaced by an in-memory fake; nothing leaves the machine.

Run from unified-gateway/:  python -m pytest tests
"""

import json
import sys
from pathlib import Path

import httpx
import pytest
from fastapi import FastAPI, HTTPException
from fastapi.responses import JSONResponse
from fastapi.testclient import TestClient

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from my_profile.api import create_profile_router  # noqa: E402

PNG = b"\x89PNG\r\n\x1a\n" + b"0" * 32
DETAILS = "/api/v1/core/profile/details"
AVATAR = "/api/v1/core/profile/avatar"
PASSWORD = "/api/v1/core/profile/password"


class FakeSupabase:
    def __init__(self):
        self.users = {
            "tok-a": self._user("uid-a", "a@example.com", {"name": "Asha Rao", "roles": ["user"], "interests": ["stocks"]}),
            "tok-b": self._user("uid-b", "b@example.com", {"name": "Bala"}),
        }
        self.passwords = {"a@example.com": "OldPass#1", "b@example.com": "Other#123"}
        self.objects, self.bucket, self.logouts = {}, False, []

    @staticmethod
    def _user(uid, email, meta):
        return {
            "id": uid, "email": email, "email_confirmed_at": "2026-01-02T00:00:00Z",
            "created_at": "2026-01-01T00:00:00Z", "user_metadata": meta,
            "app_metadata": {"provider": "email", "providers": ["email"]},
        }

    def handle(self, request: httpx.Request) -> httpx.Response:
        path = request.url.path
        token = request.headers.get("authorization", "")[7:]
        if path == "/auth/v1/user" and request.method == "PUT":
            user, body = self.users[token], json.loads(request.content)
            for key, value in body.get("data", {}).items():
                if value is None:
                    user["user_metadata"].pop(key, None)
                else:
                    user["user_metadata"][key] = value
            if "password" in body:
                self.passwords[user["email"]] = body["password"]
            return httpx.Response(200, json=user)
        if path == "/auth/v1/token":
            body = json.loads(request.content)
            good = self.passwords.get(body["email"]) == body["password"]
            return httpx.Response(200 if good else 400, json={"access_token": "temp"} if good else {})
        if path == "/auth/v1/logout":
            self.logouts.append((token, request.url.params.get("scope")))
            return httpx.Response(204)
        if path == "/storage/v1/bucket":
            assert json.loads(request.content)["public"] is False
            self.bucket = True
            return httpx.Response(200, json={})
        if path.startswith("/storage/v1/object/"):
            if request.method == "POST":
                if not self.bucket:
                    return httpx.Response(400, json={"message": "Bucket not found"})
                self.objects[path] = request.content
                return httpx.Response(200, json={})
            if request.method == "DELETE":
                self.objects.pop(path, None)
                return httpx.Response(200, json={})
            return httpx.Response(200, content=self.objects[path]) if path in self.objects else httpx.Response(404)
        raise AssertionError(f"unexpected call {request.method} {path}")


@pytest.fixture()
def env():
    fake = FakeSupabase()

    async def verify(authorization):
        user = fake.users.get((authorization or "")[7:])
        if not user:
            raise HTTPException(401, detail={"code": "UNAUTHORIZED", "message": "no"})
        return user

    app = FastAPI()
    app.include_router(create_profile_router(
        supabase_url="http://fake",
        public_headers=lambda token=None: {"Authorization": f"Bearer {token}"} if token else {},
        admin_headers=lambda: {"Authorization": "Bearer service"},
        verify_token=verify,
        to_shared_profile=lambda u: {"name": u["user_metadata"].get("name")},
        transport=httpx.MockTransport(fake.handle),
    ))

    @app.exception_handler(HTTPException)
    async def _err(_req, exc):
        return JSONResponse(status_code=exc.status_code, content={"success": False, "error": exc.detail})

    return TestClient(app), fake


A = {"Authorization": "Bearer tok-a"}
B = {"Authorization": "Bearer tok-b"}


@pytest.mark.parametrize("method,url", [
    ("get", DETAILS), ("put", DETAILS), ("post", PASSWORD), ("get", AVATAR), ("put", AVATAR),
    ("delete", AVATAR), ("post", "/api/v1/core/profile/sessions/revoke-others"),
])
def test_requires_valid_session(env, method, url):
    client, _ = env
    body = {} if url == DETAILS and method == "put" else None
    if url == PASSWORD:
        body = {"current_password": "x", "new_password": "longenough1"}
    for headers in ({}, {"Authorization": "Bearer forged"}):
        resp = client.request(method, url, headers=headers, json=body)
        assert resp.status_code == 401


def test_load_returns_stored_values_without_placeholders(env):
    client, _ = env
    data = client.get(DETAILS, headers=A).json()["data"]
    assert data["profile"]["name"] == "Asha Rao"
    assert data["profile"]["city"] is None and data["profile"]["income_range"] is None
    assert data["profile"]["preferred_sectors"] == []
    assert not any(data["profile"]["notification_prefs"].values())
    assert data["account"]["email_verified"] and data["account"]["account_type"] == "Investor"


def test_save_persists_and_leaves_other_metadata(env):
    client, fake = env
    prefs = dict(market_movements=True, watchlist_prices=False, research_updates=True, portfolio=False, email=False)
    payload = {
        "name": "  Asha R  ", "username": "Asha_R", "city": "Pune", "country": "India", "occupation": "investor",
        "knowledge_level": "intermediate", "risk_preference": "aggressive", "investment_horizon": "long",
        "preferred_market": "BOTH", "preferred_sectors": ["it", "pharma", "it"], "notification_prefs": prefs,
    }
    resp = client.put(DETAILS, headers=A, json=payload)
    assert resp.status_code == 200, resp.text
    profile = client.get(DETAILS, headers=A).json()["data"]["profile"]
    assert profile["name"] == "Asha R" and profile["username"] == "asha_r"
    assert profile["preferred_sectors"] == ["it", "pharma"] and profile["notification_prefs"] == prefs
    assert profile["investment_horizon"] == "long"
    meta = fake.users["tok-a"]["user_metadata"]
    assert meta["interests"] == ["stocks"] and meta["roles"] == ["user"]
    assert fake.users["tok-b"]["user_metadata"] == {"name": "Bala"}


def test_optional_values_can_be_cleared(env):
    client, fake = env
    client.put(DETAILS, headers=A, json={"income_range": "above_100000", "city": "Pune"})
    client.put(DETAILS, headers=A, json={"income_range": None, "city": ""})
    meta = fake.users["tok-a"]["user_metadata"]
    assert "income_range" not in meta and "city" not in meta


@pytest.mark.parametrize("payload", [
    {"name": "A"}, {"name": None}, {"username": "no spaces"}, {"risk_preference": "yolo"},
    {"preferred_sectors": ["crypto"]}, {"income_range": "lots"}, {"notification_prefs": {"email": True}},
    {"roles": ["admin"]}, {"email": "new@example.com"}, {"city": "x" * 65},
])
def test_rejects_invalid_input(env, payload):
    client, fake = env
    before = json.dumps(fake.users["tok-a"])
    assert client.put(DETAILS, headers=A, json=payload).status_code == 422
    assert json.dumps(fake.users["tok-a"]) == before


def test_password_change(env):
    client, fake = env
    wrong = client.post(PASSWORD, headers=A, json={"current_password": "nope", "new_password": "BrandNew#1"})
    assert wrong.status_code == 400 and fake.passwords["a@example.com"] == "OldPass#1"
    ok = client.post(PASSWORD, headers=A, json={"current_password": "OldPass#1", "new_password": "BrandNew#1"})
    assert ok.status_code == 200 and fake.passwords["a@example.com"] == "BrandNew#1"
    assert fake.logouts == [("temp", "local")]
    assert fake.passwords["b@example.com"] == "Other#123"


def test_password_change_refused_without_password_login(env):
    client, fake = env
    fake.users["tok-a"]["app_metadata"] = {"provider": "google", "providers": ["google"]}
    resp = client.post(PASSWORD, headers=A, json={"current_password": "x", "new_password": "BrandNew#1"})
    assert resp.status_code == 400 and resp.json()["error"]["code"] == "PASSWORD_NOT_SUPPORTED"


def test_revoke_others_keeps_current_session(env):
    client, fake = env
    assert client.post("/api/v1/core/profile/sessions/revoke-others", headers=A).status_code == 200
    assert fake.logouts == [("tok-a", "others")]


def test_avatar_lifecycle_is_per_user(env):
    client, fake = env
    assert client.put(AVATAR, headers=A, content=PNG).status_code == 200
    assert list(fake.objects) == ["/storage/v1/object/profile-avatars/uid-a"]
    assert client.get(AVATAR, headers=A).json()["data"]["data_url"].startswith("data:image/png;base64,")
    assert client.get(AVATAR, headers=B).json()["data"]["data_url"] is None
    assert client.delete(AVATAR, headers=A).status_code == 200
    assert not fake.objects and "avatar_uploaded_at" not in fake.users["tok-a"]["user_metadata"]


def test_avatar_rejects_wrong_type_and_size(env):
    client, fake = env
    assert client.put(AVATAR, headers=A, content=b"<svg onload=alert(1)>").status_code == 415
    assert client.put(AVATAR, headers=A, content=PNG + b"0" * (512 * 1024)).status_code == 413
    assert not fake.objects


def test_assets_are_allow_listed(env):
    client, _ = env
    assert client.get("/profile-assets/profile.js").status_code == 200
    assert client.get("/profile-assets/profile.css").status_code == 200
    assert client.get("/profile-assets/api.py").status_code == 404
