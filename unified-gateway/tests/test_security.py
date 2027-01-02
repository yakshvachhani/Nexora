"""Security regression tests for the gateway. Supabase and upstreams are faked."""

import base64
import importlib
import json
import sys
from pathlib import Path

import httpx
import pytest
from fastapi.testclient import TestClient

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "scripts"), str(ROOT / "tests")]

from test_profile_api import FakeSupabase  # noqa: E402

RealAsyncClient = httpx.AsyncClient


class Gateway:
    def __init__(self, module, fake, calls):
        self.module, self.fake, self.calls = module, fake, calls
        self.client = TestClient(module.app)

    def paths(self):
        return [path for _, path, _ in self.calls]


@pytest.fixture()
def gw(monkeypatch, tmp_path):
    monkeypatch.setenv("SUPABASE_URL", "http://supabase.test")
    monkeypatch.setenv("SUPABASE_PUBLISHABLE_KEY", "publishable")
    monkeypatch.setenv("SUPABASE_SECRET_KEY", "secret")
    monkeypatch.setenv("GATEWAY_DB_PATH", str(tmp_path / "ids.db"))
    for name in ("SEED_DEMO_EMAIL", "SEED_DEMO_PASSWORD", "SEED_ADMIN_EMAIL", "SEED_ADMIN_PASSWORD"):
        monkeypatch.setenv(name, "")

    fake, calls, autoconfirm = FakeSupabase(), [], {"on": False}

    def handle(request):
        path = request.url.path
        calls.append((request.method, path, dict(request.headers)))
        if request.url.host == "127.0.0.1":
            return httpx.Response(200, json={"reached": path})
        if path == "/auth/v1/user" and request.method == "GET":
            user = fake.users.get(request.headers.get("authorization", "")[7:])
            return httpx.Response(200 if user else 401, json=user or {})
        if path == "/auth/v1/recover":
            return httpx.Response(200, json={})
        if path == "/auth/v1/signup":
            body = json.loads(request.content)
            user = fake._user("uid-new", body["email"], body["data"])
            if autoconfirm["on"]:
                return httpx.Response(200, json={"access_token": "tok-new", "user": user})
            return httpx.Response(200, json=user)
        if path == "/auth/v1/admin/users":
            return httpx.Response(200, json={"users": []})
        return fake.handle(request)

    monkeypatch.setattr(httpx, "AsyncClient",
                        lambda **kw: RealAsyncClient(**{**kw, "transport": httpx.MockTransport(handle)}))
    sys.modules.pop("unified_gateway", None)
    gateway = Gateway(importlib.import_module("unified_gateway"), fake, calls)
    gateway.autoconfirm = autoconfirm
    return gateway


A = {"Authorization": "Bearer tok-a"}
B = {"Authorization": "Bearer tok-b"}


def test_demo_google_route_cannot_issue_tokens(gw):
    resp = gw.client.post("/api/v1/core/auth/google-demo", json={"name": "Mallory", "email": "a@example.com"})
    assert resp.status_code in (404, 405)
    assert "token" not in resp.text
    assert gw.calls == []  # no password reset, no sign-in
    assert "google-demo" not in (ROOT / "unified_shell.html").read_text(encoding="utf-8")


def test_user_metadata_cannot_grant_admin(gw):
    gw.fake.users["tok-a"]["user_metadata"]["roles"] = ["admin", "staff"]
    for url in ("/api/v1/core/auth/me", "/api/v1/core/profile"):
        assert gw.client.get(url, headers=A).json()["data"]["roles"] == ["user", "learner"]
    account = gw.client.get("/api/v1/core/profile/details", headers=A).json()["data"]["account"]
    assert account["account_type"] == "Investor"


def test_admin_email_address_grants_nothing(gw):
    gw.fake.users["tok-a"]["email"] = "admin@smartmoney.in"
    data = gw.client.get("/api/v1/core/profile", headers=A).json()["data"]
    assert "admin" not in data["roles"] and data["id"] >= 1000
    account = gw.client.get("/api/v1/core/profile/details", headers=A).json()["data"]["account"]
    assert account["account_type"] == "Investor"


def test_app_metadata_admin_still_works(gw):
    gw.fake.users["tok-a"]["app_metadata"]["roles"] = ["admin", "staff"]
    assert "admin" in gw.client.get("/api/v1/core/auth/me", headers=A).json()["data"]["roles"]
    account = gw.client.get("/api/v1/core/profile/details", headers=A).json()["data"]["account"]
    assert account["account_type"] == "Administrator"


@pytest.mark.parametrize("url", ["/api/v1/core/profile", "/api/v1/core/auth/me", "/api/v1/core/profile/details"])
def test_profile_requires_a_valid_token(gw, url):
    assert gw.client.get(url).status_code == 401
    assert gw.client.get(url, headers={"Authorization": "Bearer forged"}).status_code == 401


def test_users_only_ever_see_themselves(gw):
    for url in ("/api/v1/core/profile", "/api/v1/core/profile/details"):
        # Naming someone else in the query changes nothing.
        text = gw.client.get(url + "?user_id=uid-b&email=b@example.com", headers=A).text
        assert "a@example.com" in text and "b@example.com" not in text
    gw.client.put("/api/v1/core/profile", headers=A, json={"city": "Pune", "roles": ["admin"], "id": "uid-b"})
    assert "city" not in gw.fake.users["tok-b"]["user_metadata"]
    assert "roles" not in gw.fake.users["tok-a"]["user_metadata"] or gw.fake.users["tok-a"]["user_metadata"]["roles"] == ["user"]


def test_account_responses_are_not_cached(gw):
    assert gw.client.get("/api/v1/core/profile", headers=A).headers["cache-control"] == "no-store"


@pytest.mark.parametrize("token", ["demo-admin-token", "demo-user-token", "demo-token", "demo-local-token"])
def test_proxy_rejects_demo_tokens(gw, token):
    for scheme in ("Bearer", "bearer"):
        resp = gw.client.get("/api/v1/market/admin/analytics", headers={"Authorization": f"{scheme} {token}"})
        assert resp.status_code == 401
    assert gw.calls == []


def test_proxy_strips_demo_identity_headers(gw):
    gw.client.get("/api/v1/market/admin/analytics",
                  headers={"X-Demo-User": "admin", "X-Demo-User-Id": "99", "X-Demo-User-Roles": "admin"})
    forwarded = gw.calls[-1][2]
    assert not [k for k in forwarded if k.startswith("x-demo")]


def test_proxy_blocks_path_traversal(gw):
    assert gw.client.get("/modules/market/%2e%2e/%2e%2e/api/v1/market/admin/analytics").status_code == 404
    assert gw.calls == []


def test_registration_requires_email_confirmation(gw):
    body = {"name": "Owner", "email": "victim@example.com", "password": "Passw0rd!long"}
    data = gw.client.post("/api/v1/core/auth/register", json=body).json()["data"]
    assert data["confirmation_required"] and data["token"] is None
    assert "/auth/v1/admin/users" not in gw.paths()  # never force-confirmed


def test_registration_when_supabase_returns_a_session(gw):
    gw.autoconfirm["on"] = True
    body = {"name": "New", "email": "new@example.com", "password": "Passw0rd!long"}
    data = gw.client.post("/api/v1/core/auth/register", json=body).json()["data"]
    assert data["token"] == "tok-new" and "admin" not in data["user"]["roles"]


def test_password_guessing_is_limited(gw):
    url = "/api/v1/core/profile/password"
    wrong = {"current_password": "nope", "new_password": "BrandNew#123"}
    assert [gw.client.post(url, headers=A, json=wrong).status_code for _ in range(6)] == [400] * 5 + [429]
    right = {"current_password": "Other#123", "new_password": "BrandNew#123"}
    assert gw.client.post(url, headers=B, json=right).status_code == 200  # other users unaffected


def test_no_seed_accounts_by_default(gw):
    assert gw.module._seed_accounts() == []


def test_seed_accounts_need_a_strong_password_from_the_environment(gw, monkeypatch):
    monkeypatch.setenv("SEED_ADMIN_EMAIL", "ops@example.com")
    monkeypatch.setenv("SEED_ADMIN_PASSWORD", "short")
    assert gw.module._seed_accounts() == []
    monkeypatch.setenv("SEED_ADMIN_PASSWORD", "long-enough-password")
    assert gw.module._seed_accounts()[0][0] == "ops@example.com"


def test_no_hardcoded_passwords_remain():
    sources = [p for p in ROOT.rglob("*") if p.suffix in {".py", ".html", ".js", ".md", ".example"} and "tests" not in p.parts]
    for path in sources:
        text = path.read_text(encoding="utf-8")
        assert "Demo@1234" not in text and "Admin@1234" not in text, path


def test_manage_admin_changes_only_app_metadata():
    import manage_admin

    sent = []
    users = [{"id": "uid-a", "email": "a@example.com", "app_metadata": {}}]

    def handle(request):
        if request.method == "GET":
            return httpx.Response(200, json={"users": users})
        sent.append((request.url.path, json.loads(request.content)))
        return httpx.Response(200, json={})

    with httpx.Client(base_url="http://supabase.test", transport=httpx.MockTransport(handle)) as client:
        manage_admin.run(client, "grant", "A@example.com")
    assert sent == [("/auth/v1/admin/users/uid-a", {"app_metadata": {"roles": manage_admin.ADMIN_ROLES, "role": None}})]


def _jwt(method):
    claims = base64.urlsafe_b64encode(json.dumps({"amr": [{"method": method}]}).encode()).decode().rstrip("=")
    return f"h.{claims}.s"


def test_forgot_password_answers_the_same_for_any_email(gw):
    url = "/api/v1/core/auth/forgot-password"
    known = gw.client.post(url, json={"email": "a@example.com"}, headers={"Host": "evil.test"}).json()
    unknown = gw.client.post(url, json={"email": "nobody@example.com"}).json()
    assert known == unknown
    assert gw.paths() == ["/auth/v1/recover"] * 2


def test_reset_password_needs_a_recovery_session(gw):
    url, body = "/api/v1/core/auth/reset-password", {"new_password": "Fresh-Pass-123"}
    assert gw.client.post(url, json=body).status_code == 401
    assert gw.client.post(url, json=body, headers={"Authorization": "Bearer forged"}).status_code == 401
    ordinary = _jwt("password")
    gw.fake.users[ordinary] = gw.fake.users["tok-a"]
    assert gw.client.post(url, json=body, headers={"Authorization": f"Bearer {ordinary}"}).status_code == 403
    assert gw.fake.passwords["a@example.com"] == "OldPass#1"
    recovery = _jwt("recovery")
    gw.fake.users[recovery] = gw.fake.users["tok-a"]
    assert gw.client.post(url, json=body, headers={"Authorization": f"Bearer {recovery}"}).status_code == 200
    assert gw.fake.passwords["a@example.com"] == "Fresh-Pass-123"
    assert gw.fake.logouts == [(recovery, "global")]
