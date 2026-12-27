"""API contract, screening, watchlist, calendar, ICS, auth & admin RBAC tests."""
from __future__ import annotations

from tests.conftest import ADMIN_HEADERS, USER1_HEADERS


def test_health_endpoint(client):
    r = client.get("/health")
    assert r.status_code == 200
    body = r.json()
    assert body["success"] is True
    assert body["data"]["service"] == "member3-market"
    assert body["data"]["status"] == "healthy"


def test_dashboard_contract_keys(client):
    r = client.get("/api/v1/market/dashboard", headers=USER1_HEADERS)
    assert r.status_code == 200
    data = r.json()["data"]
    for key in ["indices", "commodities", "currencies", "gainers", "losers", "sentiment", "watchlist", "events", "portfolio"]:
        assert key in data
    assert isinstance(data["indices"], list) and len(data["indices"]) == 4
    assert "formula" in data["sentiment"]


def test_overview_indices_sectors_and_commodity_note(client):
    ov = client.get("/api/v1/market/overview").json()["data"]
    assert len(ov["indian_indices"]) == 8
    assert len(ov["global_indices"]) == 4
    assert len(ov["commodities"]) == 3
    assert len(ov["currencies"]) == 3
    assert len(ov["sectors"]) == 8
    assert "not indian retail" in ov["meta_info"]["commodity_note"].lower()

    g = client.get("/api/v1/market/gainers?limit=5")
    l = client.get("/api/v1/market/losers?limit=5")
    assert g.status_code == 200 and l.status_code == 200


def test_screening_compare_limit_and_null_vs_zero(client):
    # All 26 companies
    all_res = client.get("/api/v1/market/stocks?page_size=50").json()["data"]
    assert all_res["universe_count"] >= 25

    # Bank debt_to_equity should be None (distinct from 0)
    hdfc = [x for x in all_res["items"] if x["symbol"] == "HDFCBANK.NS"][0]
    assert hdfc["debt_to_equity"] is None

    # Sector + P/E filter
    it_low = client.get("/api/v1/market/stocks?sector=IT&pe_max=30").json()["data"]
    assert all(x["sector"] == "IT" and x["pe_ratio"] <= 30 for x in it_low["items"])

    # Compare <= 4 works; 5 rejected
    cmp4 = client.get("/api/v1/market/stocks?symbols=RELIANCE.NS,TCS.NS,INFY.NS,HDFCBANK.NS")
    assert cmp4.status_code == 200 and len(cmp4.json()["data"]["items"]) == 4
    cmp5 = client.get("/api/v1/market/stocks?symbols=RELIANCE.NS,TCS.NS,INFY.NS,HDFCBANK.NS,SBIN.NS")
    assert cmp5.status_code == 400


def test_stock_detail_history_indicators_and_ai_fallback(client):
    detail = client.get("/api/v1/market/stocks/RELIANCE.NS")
    assert detail.status_code == 200
    assert detail.json()["data"]["instrument"]["symbol"] == "RELIANCE.NS"

    hist = client.get("/api/v1/market/stocks/RELIANCE.NS/history?range=6M&indicators=sma,ema,rsi,macd,bb&compare=^NSEI")
    assert hist.status_code == 200
    hd = hist.json()["data"]
    assert len(hd["bars"]) == 132
    assert "sma_200" in hd["indicators"]
    assert hd["comparison"]["base_value"] == 100.0

    # AI explain gracefully falls back offline
    exp = client.post("/api/v1/market/stocks/RELIANCE.NS/explain", json={"language": "en"})
    assert exp.status_code == 200
    assert exp.json()["data"]["provider_status"] == "fallback_deterministic"


def test_watchlist_crud_and_alerts(client):
    # Unauthenticated rejected
    assert client.get("/api/v1/market/watchlist").status_code == 401

    wl = client.post("/api/v1/market/watchlist", json={"name": "IT Core"}, headers=USER1_HEADERS)
    assert wl.status_code == 201
    wl_id = wl.json()["data"]["id"]

    add = client.post(
        f"/api/v1/market/watchlist/{wl_id}/items",
        json={"symbol": "TCS.NS", "alert_above": 1000.0},
        headers=USER1_HEADERS,
    )
    assert add.status_code == 201
    assert add.json()["data"]["alert_status"] == "ABOVE_THRESHOLD"

    ren = client.patch(f"/api/v1/market/watchlist/{wl_id}", json={"name": "IT Leaders"}, headers=USER1_HEADERS)
    assert ren.status_code == 200 and ren.json()["data"]["name"] == "IT Leaders"

    rm = client.delete(f"/api/v1/market/watchlist/{wl_id}/items/TCS.NS", headers=USER1_HEADERS)
    assert rm.status_code == 200
    assert client.delete(f"/api/v1/market/watchlist/{wl_id}", headers=USER1_HEADERS).status_code == 200


def test_calendar_ics_and_admin_rbac(client):
    cal = client.get("/api/v1/market/calendar?view=all&country=IN&category=rbi")
    assert cal.status_code == 200
    events = cal.json()["data"]["events"]
    assert len(events) >= 1
    ev_id = events[0]["id"]

    ics = client.get(f"/api/v1/market/events/{ev_id}/ics")
    assert ics.status_code == 200
    assert "BEGIN:VCALENDAR" in ics.text

    # Non-admin denied on /admin/*
    assert client.get("/api/v1/market/admin/analytics", headers=USER1_HEADERS).status_code == 403

    # Admin allowed
    ana = client.get("/api/v1/market/admin/analytics", headers=ADMIN_HEADERS)
    assert ana.status_code == 200
    assert ana.json()["data"]["instruments_count"] >= 40
    fresh = client.get("/api/v1/market/admin/freshness", headers=ADMIN_HEADERS)
    assert fresh.status_code == 200
