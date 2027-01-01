"""Pytest suite for SmartMoney Member 2 (AI & Financial News Intelligence)."""

from __future__ import annotations

import os
import sys
from pathlib import Path
from unittest.mock import AsyncMock, patch

import httpx
import pytest
from fastapi.testclient import TestClient

# Ensure member2-ai root is importable
ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

# Configure isolated test environment BEFORE importing app
os.environ["APP_ENV"] = "test"
os.environ["DEMO_MODE"] = "true"
os.environ["ALLOW_DEMO_AUTH"] = "true"
os.environ["ALLOW_CROSS_SERVICE_MOCKS"] = "true"
os.environ["DATABASE_URL"] = f"sqlite:///{(ROOT / 'tests' / '_test_member2.sqlite3').as_posix()}"
os.environ["SUPABASE_URL"] = ""
os.environ["SUPABASE_JWKS_URL"] = ""

from backend.config import get_settings  # noqa: E402

get_settings.cache_clear()

from backend.database import SessionLocal, init_db  # noqa: E402
from backend.main import app  # noqa: E402
from backend.models.ai_models import NewsSource  # noqa: E402
from backend.schemas.ai_schemas import VerifiedUser  # noqa: E402
from backend.services.ai_provider import generate_structured_with_fallback  # noqa: E402
from backend.services.news_ingestion import ingest_articles_batch  # noqa: E402
from backend.services.service_clients import get_current_user, require_admin_user  # noqa: E402
from backend.utils.seed_runner import seed_demo_data  # noqa: E402
from backend.schemas.ai_schemas import StructuredExplanationPayload  # noqa: E402


@pytest.fixture(scope="module")
def client():
    db_file = ROOT / "tests" / "_test_member2.sqlite3"
    if db_file.exists():
        db_file.unlink()
    init_db()
    db = SessionLocal()
    seed_demo_data(db)
    db.close()
    with TestClient(app) as c:
        yield c
    if db_file.exists():
        db_file.unlink()


def test_health_and_dashboard_envelope(client):
    r = client.get("/health")
    assert r.status_code == 200
    assert r.json()["success"] is True

    d = client.get("/api/v1/ai/dashboard?language=en")
    assert d.status_code == 200
    body = d.json()
    assert body["success"] is True
    for key in ("briefing", "trending_news", "recommended_news"):
        assert key in body["data"]
    assert body["meta"]["is_demo"] is True


@pytest.mark.parametrize("lang", ["en", "hi", "gu"])
def test_article_123_all_languages_and_facts(client, lang):
    res = client.get(f"/api/v1/ai/news/123?language={lang}")
    assert res.status_code == 200
    data = res.json()["data"]
    assert data["id"] == 123
    assert data["primary_topic"] == "interest_rates"
    assert data["is_demo"] is True

    facts = client.get(f"/api/v1/ai/news/123/facts?language={lang}")
    assert facts.status_code == 200
    fdata = facts.json()["data"]
    assert fdata["article_id"] == 123
    assert len(fdata["verified_facts"]) >= 1
    assert fdata["source_urls"]

    expl = client.get(f"/api/v1/ai/news/123/explanation?language={lang}&difficulty=beginner")
    assert expl.status_code == 200
    edata = expl.json()["data"]["explanation"]
    assert "reported_facts" in edata
    assert "interpretations" in edata
    assert "hypothetical_scenarios" in edata


def test_duplicate_ingestion_prevention():
    db = SessionLocal()
    try:
        src = db.query(NewsSource).first()
        batch = [
            {"title": "RBI Test Release", "url": "https://www.rbi.org.in/test-dedupe-1", "excerpt": "Sample excerpt"},
            {"title": "RBI Test Release Duplicate", "url": "https://www.rbi.org.in/test-dedupe-1/", "excerpt": "Dup"},
        ]
        first = ingest_articles_batch(db, src, batch)
        second = ingest_articles_batch(db, src, batch)
        assert first["inserted"] == 1
        assert first["skipped"] == 1
        assert second["inserted"] == 0
    finally:
        db.close()


def test_scam_detector_three_cases_and_redaction(client):
    # 1. Suspicious promise + OTP + PII + URL
    r1 = client.post(
        "/api/v1/ai/scam/check",
        json={
            "text": "URGENT! Guaranteed 10x profit! Join our VIP Telegram group, share OTP 987654, call 9876543210, email scam@test.com, click bit.ly/scam",
            "channel": "whatsapp",
            "language": "en",
        },
    )
    assert r1.status_code == 200
    d1 = r1.json()["data"]
    assert d1["severity"] == "high"
    assert d1["risk_score"] >= 50
    assert "987654" not in d1["redacted_preview"]
    assert "9876543210" not in d1["redacted_preview"]
    assert "scam@test.com" not in d1["redacted_preview"]
    assert r1.json()["meta"]["raw_stored"] is False
    assert r1.json()["meta"]["urls_fetched"] is False

    # 2. Benign "never share OTP" warning
    r2 = client.post(
        "/api/v1/ai/scam/check",
        json={
            "text": "Safety alert: Banks and RBI never ask you to share your OTP, PIN, or CVV.",
            "channel": "sms",
            "language": "en",
        },
    )
    assert r2.status_code == 200
    d2 = r2.json()["data"]
    assert d2["is_benign_warning"] is True
    assert d2["severity"] == "none_detected"

    # 3. Neutral text (never implies guaranteed safety)
    r3 = client.post(
        "/api/v1/ai/scam/check",
        json={"text": "Let us meet tomorrow to review our family monthly budget.", "channel": "other", "language": "en"},
    )
    assert r3.status_code == 200
    d3 = r3.json()["data"]
    assert d3["severity"] == "none_detected"
    assert "never implies" in d3["important_notice"].lower()


def test_bookmark_and_chat_cross_user_isolation(client):
    user1 = VerifiedUser(id=101, name="User One", roles=["user"], language="en")
    user2 = VerifiedUser(id=202, name="User Two", roles=["user"], language="en")

    # User 1 creates bookmark & chat thread
    app.dependency_overrides[get_current_user] = lambda: user1
    bm_res = client.post("/api/v1/ai/bookmarks", json={"article_id": 123, "note": "Check EMI"})
    assert bm_res.status_code == 201
    bm_id = bm_res.json()["data"]["id"]

    ch_res = client.post("/api/v1/ai/chat", json={"message": "Explain repo rate", "context_type": "article", "context_id": "123"})
    assert ch_res.status_code == 200
    session_id = ch_res.json()["data"]["session_id"]

    # User 2 cannot delete User 1's bookmark or read/delete User 1's chat session
    app.dependency_overrides[get_current_user] = lambda: user2
    assert client.delete(f"/api/v1/ai/bookmarks/{bm_id}").status_code == 404
    assert client.get(f"/api/v1/ai/chat/sessions/{session_id}").status_code == 404
    assert client.delete(f"/api/v1/ai/chat/sessions/{session_id}").status_code == 404

    app.dependency_overrides.clear()


def test_member4_calculator_contract_fixture(client):
    res = client.post(
        "/api/v1/ai/impact/calculate",
        json={"calc_type": "expense-impact", "payload": {"monthly_expense": 4000, "percentage_change": 10}},
    )
    assert res.status_code == 200
    payload = res.json()["data"]["result"]
    assert payload["new_expense"] == 4400
    assert payload["monthly_difference"] == 400
    assert payload["annual_difference"] == 4800


def test_explain_and_quiz_wording_endpoints(client):
    exp = client.post(
        "/api/v1/ai/explain/company",
        json={"language": "en", "evidence": {"symbol": "RELIANCE.NS", "change_pct": -3.2, "sources": []}},
    )
    assert exp.status_code == 200
    for k in ("summary", "observations", "possible_factors", "uncertainties", "sources"):
        assert k in exp.json()["data"]

    qw = client.post(
        "/api/v1/ai/quiz/wording",
        json={"topic": "interest_rates", "language": "en", "approved_facts": ["A 25 bps hike equals 0.25 percentage points."]},
    )
    assert qw.status_code == 200
    assert len(qw.json()["data"]["suggestions"]) == 1


@pytest.mark.asyncio
async def test_provider_timeout_and_malformed_output_fallback():
    db = SessionLocal()
    try:
        mock_provider = AsyncMock()
        mock_provider.name = "gemini"
        mock_provider.model_name = "gemini-test"
        mock_provider.generate_text = AsyncMock(side_effect=httpx.TimeoutException("timeout"))

        with patch("backend.services.ai_provider._get_active_provider", return_value=mock_provider):
            obj, prov, _, is_fb = await generate_structured_with_fallback(
                db,
                feature="test_timeout",
                language="en",
                system_instruction="test",
                untrusted_data="data",
                response_model=StructuredExplanationPayload,
                fallback_factory=lambda: {
                    "what_happened": "fallback",
                    "why_it_happened": "fallback",
                    "why_it_matters": "fallback",
                    "near_term_effects": "fallback",
                    "longer_term_effects": "fallback",
                    "historical_context": "fallback",
                },
            )
            assert prov == "template"
            assert is_fb is True
            assert obj.what_happened == "fallback"

        mock_provider.generate_text = AsyncMock(return_value=("NOT VALID JSON {{{", 10, 5))
        with patch("backend.services.ai_provider._get_active_provider", return_value=mock_provider):
            obj2, prov2, _, is_fb2 = await generate_structured_with_fallback(
                db,
                feature="test_malformed",
                language="en",
                system_instruction="test",
                untrusted_data="data",
                response_model=StructuredExplanationPayload,
                fallback_factory=lambda: {
                    "what_happened": "safe-fallback",
                    "why_it_happened": "x",
                    "why_it_matters": "x",
                    "near_term_effects": "x",
                    "longer_term_effects": "x",
                    "historical_context": "x",
                },
            )
            assert prov2 == "template"
            assert is_fb2 is True
            assert obj2.what_happened == "safe-fallback"
    finally:
        db.close()


def test_admin_requires_staff_role(client):
    app.dependency_overrides[require_admin_user] = lambda: (_ for _ in ()).throw(
        __import__("backend.schemas.common", fromlist=["AppError"]).AppError("FORBIDDEN", "Staff required", 403)
    )
    assert client.get("/api/v1/ai/admin/usage").status_code == 403
    app.dependency_overrides.clear()
