"""Verification tests for SmartMoney Legal Policy (PDF-only native shell module)."""

import importlib
import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

ROOT = Path(__file__).resolve().parents[1]
LEGAL_DIR = ROOT / "legal"
sys.path[:0] = [str(ROOT)]


@pytest.fixture()
def client(monkeypatch, tmp_path):
    monkeypatch.setenv("SUPABASE_URL", "http://supabase.test")
    monkeypatch.setenv("SUPABASE_PUBLISHABLE_KEY", "publishable")
    monkeypatch.setenv("SUPABASE_SECRET_KEY", "secret")
    monkeypatch.setenv("GATEWAY_DB_PATH", str(tmp_path / "ids.db"))
    sys.modules.pop("unified_gateway", None)
    mod = importlib.import_module("unified_gateway")
    return TestClient(mod.app)


@pytest.mark.parametrize("path", ["/legal", "/legal/", "/legal/privacy-policy", "/privacy-policy", "/terms"])
def test_legal_routes_serve_native_shell(client, path):
    resp = client.get(path)
    assert resp.status_code == 200
    assert "text/html" in resp.headers["content-type"]
    assert "/legal-assets/policy.css" in resp.text
    assert "/legal-assets/policy.js" in resp.text


def test_legal_assets_allowlisted_and_pdf_served(client):
    for asset, expected_ct in (
        ("policy.css", "text/css"),
        ("policy.js", "text/javascript"),
        ("SmartMoney_Legal_Policy_Continuous.pdf", "application/pdf"),
    ):
        resp = client.get(f"/legal-assets/{asset}")
        assert resp.status_code == 200, asset
        assert expected_ct in resp.headers["content-type"]

    assert client.get("/legal-assets/unknown.js").status_code == 404
    assert client.get("/legal-assets/%2e%2e/unified_gateway.py").status_code == 404
    # Old draft HTML files must not remain.
    assert sorted(p.name for p in LEGAL_DIR.iterdir()) == [
        "SmartMoney_Legal_Policy_Continuous.pdf",
        "policy.css",
        "policy.js",
    ]


def test_policy_contains_all_16_pdf_sections():
    js = (LEGAL_DIR / "policy.js").read_text(encoding="utf-8")
    for n in range(1, 17):
        assert f'id="sec-{n}"' in js
        assert f'["sec-{n}"' in js
    assert "Terms of Use, Risk Disclosure and Privacy Policy" in js
    assert "10. PRIVACY POLICY" in js
    assert "16. GOVERNING LAW AND DISPUTES" in js
    assert "/legal-assets/SmartMoney_Legal_Policy_Continuous.pdf" in js


def test_nav_and_shell_link_to_legal_policy():
    nav = (ROOT / "shell_nav" / "nav.js").read_text(encoding="utf-8")
    shell = (ROOT / "unified_shell.html").read_text(encoding="utf-8")
    assert '["/legal", "Legal Policy", "shield"]' in nav
    assert "renderLegalPage" in shell
    assert "sm-auth-policy-link" in shell
    assert 'data-footer-nav="/legal"' in shell


def test_protected_routes_remain_protected(client):
    for url in ("/api/v1/core/profile", "/api/v1/core/auth/me", "/api/v1/core/profile/details"):
        assert client.get(url).status_code == 401
