"""Comprehensive tests for paper portfolio transactions, idempotency, concurrency, isolation, and ledger reconciliation."""
from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from decimal import Decimal

from sqlalchemy import select

from backend.database import SessionLocal
from backend.models.market import MarketTransaction
from backend.services import portfolio_service
from tests.conftest import USER1_HEADERS, USER2_HEADERS


def test_initial_funding_only_once_and_reconciled(client):
    r1 = client.get("/api/v1/market/portfolio", headers=USER1_HEADERS)
    assert r1.status_code == 200
    d1 = r1.json()["data"]
    assert d1["summary"]["initial_cash"] == 100000.0
    assert d1["summary"]["cash_balance"] == 100000.0
    assert d1["reconciliation"]["is_reconciled"] is True

    # Calling again never grants a second ₹1,00,000
    r2 = client.get("/api/v1/market/portfolio", headers=USER1_HEADERS)
    assert r2.json()["data"]["summary"]["cash_balance"] == 100000.0
    hist = client.get("/api/v1/market/portfolio/history", headers=USER1_HEADERS).json()["data"]
    fund_txs = [t for t in hist["transactions"] if t["tx_type"] == "FUND"]
    assert len(fund_txs) == 1


def test_buy_idempotency_partial_sell_full_exit_and_reconcile(client):
    # Reset cleanly first
    assert client.post("/api/v1/market/portfolio/reset", json={"confirm": True}, headers=USER1_HEADERS).status_code == 200

    # Buy 10 shares of RELIANCE.NS with idempotency key
    payload = {
        "symbol": "RELIANCE.NS",
        "quantity": 10,
        "idempotency_key": "test-buy-rel-001",
        "journal": {"reason_category": "fundamentals", "confidence_level": 4, "thesis_note": "PRIVATE SECRET NOTE"},
    }
    b1 = client.post("/api/v1/market/portfolio/buy", json=payload, headers=USER1_HEADERS)
    assert b1.status_code == 200
    tx1 = b1.json()["data"]
    assert tx1["idempotent_replay"] is False
    assert tx1["fees"] > 0

    # Duplicate identical request replays original tx without double-debiting
    b2 = client.post("/api/v1/market/portfolio/buy", json=payload, headers=USER1_HEADERS)
    assert b2.status_code == 200
    tx2 = b2.json()["data"]
    assert tx2["idempotent_replay"] is True
    assert tx2["id"] == tx1["id"]

    pf_after_buy = client.get("/api/v1/market/portfolio", headers=USER1_HEADERS).json()["data"]
    rel_holding = [h for h in pf_after_buy["holdings"] if h["symbol"] == "RELIANCE.NS"][0]
    assert rel_holding["quantity"] == 10.0
    assert pf_after_buy["reconciliation"]["is_reconciled"] is True

    # Partial sell 4 shares
    s1 = client.post("/api/v1/market/portfolio/sell", json={"symbol": "RELIANCE.NS", "quantity": 4, "idempotency_key": "test-sell-rel-001"}, headers=USER1_HEADERS)
    assert s1.status_code == 200
    pf_mid = client.get("/api/v1/market/portfolio", headers=USER1_HEADERS).json()["data"]
    assert pf_mid["holdings"][0]["quantity"] == 6.0
    assert pf_mid["reconciliation"]["is_reconciled"] is True

    # Cannot oversell remaining 6 shares
    oversell = client.post("/api/v1/market/portfolio/sell", json={"symbol": "RELIANCE.NS", "quantity": 7, "idempotency_key": "test-oversell-rel"}, headers=USER1_HEADERS)
    assert oversell.status_code == 400
    assert oversell.json()["error"]["code"] == "INSUFFICIENT_HOLDINGS"

    # Full exit remaining 6 shares
    s2 = client.post("/api/v1/market/portfolio/sell", json={"symbol": "RELIANCE.NS", "quantity": 6, "idempotency_key": "test-sell-rel-002"}, headers=USER1_HEADERS)
    assert s2.status_code == 200
    pf_exit = client.get("/api/v1/market/portfolio", headers=USER1_HEADERS).json()["data"]
    assert len(pf_exit["holdings"]) == 0
    assert pf_exit["reconciliation"]["is_reconciled"] is True


def test_invalid_orders_and_reset_confirmation(client):
    # Nonpositive qty
    bad_qty = client.post("/api/v1/market/portfolio/buy", json={"symbol": "RELIANCE.NS", "quantity": 0}, headers=USER1_HEADERS)
    assert bad_qty.status_code == 422

    # Fractional qty rejected for equities
    frac = client.post("/api/v1/market/portfolio/buy", json={"symbol": "RELIANCE.NS", "quantity": 1.5}, headers=USER1_HEADERS)
    assert frac.status_code == 422

    # Unsupported index instrument cannot be paper-traded
    bad_inst = client.post("/api/v1/market/portfolio/buy", json={"symbol": "^NSEI", "quantity": 1}, headers=USER1_HEADERS)
    assert bad_inst.status_code == 400
    assert bad_inst.json()["error"]["code"] == "UNSUPPORTED_INSTRUMENT"

    # Reset requires confirm: true
    no_conf = client.post("/api/v1/market/portfolio/reset", json={"confirm": False}, headers=USER1_HEADERS)
    assert no_conf.status_code == 400
    assert no_conf.json()["error"]["code"] == "RESET_CONFIRMATION_REQUIRED"


def test_cross_user_isolation(client):
    # User 2 gets independent ₹1,00,000 portfolio and cannot see User 1's journal note
    client.post("/api/v1/market/portfolio/reset", json={"confirm": True}, headers=USER2_HEADERS)
    pf2 = client.get("/api/v1/market/portfolio", headers=USER2_HEADERS).json()["data"]
    assert pf2["summary"]["cash_balance"] == 100000.0
    assert len(pf2["holdings"]) == 0
    j2 = client.get("/api/v1/market/portfolio/journal", headers=USER2_HEADERS).json()["data"]
    assert all("PRIVATE SECRET NOTE" not in (e.get("thesis_note") or "") for e in j2["entries"])


def test_concurrent_overspend_blocked(test_app):
    # Ensure user 2 starts with ₹1,00,000
    db0 = SessionLocal()
    try:
        portfolio_service.reset_portfolio(db0, user_id=2, confirm=True)
    finally:
        db0.close()

    # Try two concurrent buys of ~₹70k each (only one can succeed out of ₹1,00,000!)
    def _buy_worker(i: int):
        db = SessionLocal()
        try:
            portfolio_service.execute_buy(
                db=db,
                user_id=2,
                symbol="MARUTI.NS",  # ~₹11,190/share => 6 shares ≈ ₹67,140
                quantity=Decimal("6"),
                idempotency_key=f"conc-test-{i}",
            )
            return "OK"
        except Exception as exc:
            return f"ERR:{getattr(exc, 'code', type(exc).__name__)}"
        finally:
            db.close()

    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(_buy_worker, [1, 2]))

    assert results.count("OK") == 1
    assert any("INSUFFICIENT_CASH" in r for r in results)

    db_chk = SessionLocal()
    try:
        pf = portfolio_service.get_portfolio_view(db_chk, user_id=2)
        assert pf["summary"]["cash_balance"] >= 0
        assert pf["reconciliation"]["is_reconciled"] is True
    finally:
        db_chk.close()


def test_anonymized_ai_journal_stats_exclude_private_data(db_session):
    stats = portfolio_service.get_anonymized_stats_for_ai(db_session, user_id=1)
    serialized = str(stats)
    assert "PRIVATE SECRET NOTE" not in serialized
    assert "user_id" not in stats
    assert "name" not in stats


def test_historical_replay_order_mode(client):
    client.post("/api/v1/market/portfolio/reset", json={"confirm": True}, headers=USER2_HEADERS)
    r = client.post(
        "/api/v1/market/portfolio/buy",
        json={"symbol": "HDFCBANK.NS", "quantity": 2, "as_of_date": "2026-12-04", "idempotency_key": "replay-hdfc-01"},
        headers=USER2_HEADERS,
    )
    assert r.status_code == 200
    tx = r.json()["data"]
    assert tx["execution_mode"] == "REPLAY"
    assert tx["as_of_date"] == "2026-12-04"
