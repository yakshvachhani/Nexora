"""Database schema ownership, table presence, and idempotent seeding tests."""
from __future__ import annotations

from sqlalchemy import func, inspect, select

from backend.database import engine
from backend.models.market import MarketHistoricalPrice, MarketInstrument
from backend.utils.seed import seed_market_database

EXPECTED_TABLES = {
    "market_instruments",
    "market_companies",
    "market_sectors",
    "market_historical_prices",
    "market_current_quotes",
    "market_fundamentals",
    "market_financial_statements",
    "market_corporate_actions",
    "market_watchlists",
    "market_watchlist_items",
    "market_saved_screeners",
    "market_portfolios",
    "market_holdings",
    "market_transactions",
    "market_portfolio_snapshots",
    "market_investment_journal",
    "market_economic_events",
    "market_event_reminders",
    "market_movement_analysis",
    "market_data_cache",
}


def test_all_20_market_tables_exist_and_strictly_owned(test_app):
    inspector = inspect(engine)
    tables = set(inspector.get_table_names())
    assert EXPECTED_TABLES.issubset(tables)
    # Must never create other members' tables
    for forbidden in ("core_", "ai_", "learn_"):
        assert not any(t.startswith(forbidden) for t in tables)


def test_seed_is_idempotent(db_session):
    c_before = db_session.scalar(select(func.count(MarketInstrument.id)))
    h_before = db_session.scalar(select(func.count(MarketHistoricalPrice.id)))
    seed_market_database(db_session, force=False)
    c_after = db_session.scalar(select(func.count(MarketInstrument.id)))
    h_after = db_session.scalar(select(func.count(MarketHistoricalPrice.id)))
    assert c_before == c_after and c_after >= 44
    assert h_before == h_after and h_after >= 44 * 250
