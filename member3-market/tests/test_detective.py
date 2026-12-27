"""Tests for Market Movement Detective: no look-ahead, relative return, volume ratio, AI outage fallback."""
from __future__ import annotations

from datetime import date

from backend.services.detective_service import analyze_movement
from backend.services.fixtures import SHARP_DECLINE_DATE, SHARED_SCENARIO_DATE


def test_sharp_decline_case_study_and_no_lookahead(db_session):
    res = analyze_movement(db_session, "TECHM.NS", analysis_date=SHARP_DECLINE_DATE, benchmark_symbol="^NSEI", save_snapshot=False)
    assert res["no_look_ahead_enforced"] is True
    assert res["data_cut_off_date"] == SHARP_DECLINE_DATE.isoformat()
    assert res["metrics"]["stock_return_pct"] < -5.0
    assert res["metrics"]["volume_ratio"] > 2.5
    assert res["metrics"]["relative_to_benchmark_pp"] is not None

    # Ensure NO timeline bar or marker leaks a future date!
    cutoff = date.fromisoformat(res["data_cut_off_date"])
    for b in res["timeline"]["bars"]:
        assert date.fromisoformat(b["date"]) <= cutoff
    for m in res["timeline"]["markers"]:
        assert date.fromisoformat(m["date"]) <= cutoff
    for sm in res["similar_historical_moves"]:
        assert date.fromisoformat(sm["date"]) < cutoff

    # Verified fictional filing should be ranked #1
    assert res["evidence_items"][0]["category"] == "verified_event"


def test_detective_article_123_shared_scenario_and_ai_fallback(client):
    r = client.get(f"/api/v1/market/detective/HDFCBANK.NS?date={SHARED_SCENARIO_DATE.isoformat()}&include_ai=true&language=hi")
    assert r.status_code == 200
    body = r.json()
    assert body["success"] is True
    assert body["meta"]["no_look_ahead_enforced"] is True
    data = body["data"]
    assert data["metrics"]["stock_return_pct"] < -2.0
    assert any(ev.get("related_article_id") == 123 for ev in data["evidence_items"])
    # AI service is unreachable in tests -> must gracefully return deterministic factual fallback
    assert data["ai_explanation"]["provider_status"] == "fallback_deterministic"
    assert len(data["ai_explanation"]["observations"]) >= 1
    assert len(data["missing_evidence"]) >= 1
