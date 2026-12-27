"""All 20 market_* SQLAlchemy 2.0 ORM models owned by Member 3.

Compatible with MySQL 8 (utf8mb4, DECIMAL, BIGINT PKs) and SQLite for isolated tests.
"""
from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal
from typing import Any, Optional

from sqlalchemy import (
    BigInteger,
    Boolean,
    Date,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    JSON,
    Numeric,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from backend.database import Base
from backend.utils.formatting import utc_now

# Integer autoincrement PK on SQLite; BIGINT autoincrement PK on MySQL 8
PKInt = Integer().with_variant(BigInteger, "mysql")


class MarketSector(Base):
    __tablename__ = "market_sectors"

    id: Mapped[int] = mapped_column(PKInt, primary_key=True, autoincrement=True)
    code: Mapped[str] = mapped_column(String(40), unique=True, nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    benchmark_symbol: Mapped[Optional[str]] = mapped_column(String(40), nullable=True)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, onupdate=utc_now, nullable=False)


class MarketInstrument(Base):
    __tablename__ = "market_instruments"

    id: Mapped[int] = mapped_column(PKInt, primary_key=True, autoincrement=True)
    symbol: Mapped[str] = mapped_column(String(40), unique=True, nullable=False, index=True)
    provider_symbol: Mapped[str] = mapped_column(String(60), nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(180), nullable=False, index=True)
    short_name: Mapped[Optional[str]] = mapped_column(String(80), nullable=True)
    instrument_type: Mapped[str] = mapped_column(String(30), nullable=False, index=True)  # equity|index|global_index|commodity|currency
    exchange: Mapped[str] = mapped_column(String(20), nullable=False, index=True)
    exchange_alt_symbol: Mapped[Optional[str]] = mapped_column(String(40), nullable=True)  # BSE/NSE alternate
    isin: Mapped[Optional[str]] = mapped_column(String(20), nullable=True)
    currency: Mapped[str] = mapped_column(String(10), nullable=False, default="INR")
    unit: Mapped[str] = mapped_column(String(40), nullable=False, default="share")
    timezone: Mapped[str] = mapped_column(String(40), nullable=False, default="Asia/Kolkata")
    sector_id: Mapped[Optional[int]] = mapped_column(ForeignKey("market_sectors.id", ondelete="SET NULL"), nullable=True)
    region: Mapped[str] = mapped_column(String(20), nullable=False, default="IN")  # IN|US|JP|GLOBAL
    is_benchmark: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    is_tradable_paper: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    adjustment_basis: Mapped[str] = mapped_column(String(60), nullable=False, default="split_adjusted_close")
    data_delay_note: Mapped[str] = mapped_column(String(120), nullable=False, default="Delayed / Demo fixture")
    source_name: Mapped[str] = mapped_column(String(80), nullable=False, default="SmartMoney Demo Fixture")
    is_demo: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, onupdate=utc_now, nullable=False)

    sector: Mapped[Optional[MarketSector]] = relationship("MarketSector")
    company: Mapped[Optional["MarketCompany"]] = relationship("MarketCompany", back_populates="instrument", uselist=False)
    quote: Mapped[Optional["MarketCurrentQuote"]] = relationship("MarketCurrentQuote", back_populates="instrument", uselist=False)


class MarketCompany(Base):
    __tablename__ = "market_companies"

    id: Mapped[int] = mapped_column(PKInt, primary_key=True, autoincrement=True)
    instrument_id: Mapped[int] = mapped_column(ForeignKey("market_instruments.id", ondelete="CASCADE"), unique=True, nullable=False)
    industry: Mapped[str] = mapped_column(String(120), nullable=False, index=True)
    cap_bracket: Mapped[str] = mapped_column(String(20), nullable=False, index=True)  # large|mid|small
    market_cap_cr: Mapped[Optional[Decimal]] = mapped_column(Numeric(18, 2), nullable=True)
    headquarters: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    founded_year: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    website: Mapped[Optional[str]] = mapped_column(String(200), nullable=True)
    logo_label: Mapped[Optional[str]] = mapped_column(String(12), nullable=True)
    summary: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    business_model: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    products: Mapped[Optional[list[str]]] = mapped_column(JSON, nullable=True)
    customers: Mapped[Optional[list[str]]] = mapped_column(JSON, nullable=True)
    competitors: Mapped[Optional[list[str]]] = mapped_column(JSON, nullable=True)
    promoter_holding_pct: Mapped[Optional[Decimal]] = mapped_column(Numeric(8, 2), nullable=True)
    fii_holding_pct: Mapped[Optional[Decimal]] = mapped_column(Numeric(8, 2), nullable=True)
    dii_holding_pct: Mapped[Optional[Decimal]] = mapped_column(Numeric(8, 2), nullable=True)
    public_holding_pct: Mapped[Optional[Decimal]] = mapped_column(Numeric(8, 2), nullable=True)
    ownership_as_of: Mapped[Optional[str]] = mapped_column(String(40), nullable=True)
    disclosures: Mapped[Optional[list[dict[str, Any]]]] = mapped_column(JSON, nullable=True)
    source_name: Mapped[str] = mapped_column(String(120), nullable=False, default="SmartMoney Demo Fixture")
    is_demo: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, onupdate=utc_now, nullable=False)

    instrument: Mapped[MarketInstrument] = relationship("MarketInstrument", back_populates="company")


class MarketHistoricalPrice(Base):
    __tablename__ = "market_historical_prices"
    __table_args__ = (
        UniqueConstraint("instrument_id", "trade_date", name="uq_market_hist_inst_date"),
        Index("ix_market_hist_inst_date_desc", "instrument_id", "trade_date"),
    )

    id: Mapped[int] = mapped_column(PKInt, primary_key=True, autoincrement=True)
    instrument_id: Mapped[int] = mapped_column(ForeignKey("market_instruments.id", ondelete="CASCADE"), nullable=False)
    trade_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    open_price: Mapped[Optional[Decimal]] = mapped_column(Numeric(18, 4), nullable=True)
    high_price: Mapped[Optional[Decimal]] = mapped_column(Numeric(18, 4), nullable=True)
    low_price: Mapped[Optional[Decimal]] = mapped_column(Numeric(18, 4), nullable=True)
    close_price: Mapped[Decimal] = mapped_column(Numeric(18, 4), nullable=False)
    adj_close_price: Mapped[Optional[Decimal]] = mapped_column(Numeric(18, 4), nullable=True)
    volume: Mapped[Optional[int]] = mapped_column(BigInteger, nullable=True)
    source_name: Mapped[str] = mapped_column(String(80), nullable=False, default="SmartMoney Demo Fixture")
    is_demo: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    fetched_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, nullable=False)


class MarketCurrentQuote(Base):
    __tablename__ = "market_current_quotes"

    id: Mapped[int] = mapped_column(PKInt, primary_key=True, autoincrement=True)
    instrument_id: Mapped[int] = mapped_column(ForeignKey("market_instruments.id", ondelete="CASCADE"), unique=True, nullable=False)
    last_price: Mapped[Optional[Decimal]] = mapped_column(Numeric(18, 4), nullable=True)
    previous_close: Mapped[Optional[Decimal]] = mapped_column(Numeric(18, 4), nullable=True)
    open_price: Mapped[Optional[Decimal]] = mapped_column(Numeric(18, 4), nullable=True)
    day_high: Mapped[Optional[Decimal]] = mapped_column(Numeric(18, 4), nullable=True)
    day_low: Mapped[Optional[Decimal]] = mapped_column(Numeric(18, 4), nullable=True)
    week_52_high: Mapped[Optional[Decimal]] = mapped_column(Numeric(18, 4), nullable=True)
    week_52_low: Mapped[Optional[Decimal]] = mapped_column(Numeric(18, 4), nullable=True)
    price_change: Mapped[Optional[Decimal]] = mapped_column(Numeric(18, 4), nullable=True)
    percent_change: Mapped[Optional[Decimal]] = mapped_column(Numeric(10, 4), nullable=True)
    volume: Mapped[Optional[int]] = mapped_column(BigInteger, nullable=True)
    avg_volume_20d: Mapped[Optional[int]] = mapped_column(BigInteger, nullable=True)
    market_status: Mapped[str] = mapped_column(String(20), nullable=False, default="CLOSED")
    quote_timestamp: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=utc_now)
    freshness_seconds: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    source_name: Mapped[str] = mapped_column(String(80), nullable=False, default="SmartMoney Demo Fixture")
    data_note: Mapped[Optional[str]] = mapped_column(String(200), nullable=True)
    is_demo: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, onupdate=utc_now, nullable=False)

    instrument: Mapped[MarketInstrument] = relationship("MarketInstrument", back_populates="quote")


class MarketFundamental(Base):
    __tablename__ = "market_fundamentals"

    id: Mapped[int] = mapped_column(PKInt, primary_key=True, autoincrement=True)
    instrument_id: Mapped[int] = mapped_column(ForeignKey("market_instruments.id", ondelete="CASCADE"), unique=True, nullable=False)
    pe_ratio: Mapped[Optional[Decimal]] = mapped_column(Numeric(12, 4), nullable=True)
    pb_ratio: Mapped[Optional[Decimal]] = mapped_column(Numeric(12, 4), nullable=True)
    eps: Mapped[Optional[Decimal]] = mapped_column(Numeric(14, 4), nullable=True)
    roe_pct: Mapped[Optional[Decimal]] = mapped_column(Numeric(10, 4), nullable=True)
    roce_pct: Mapped[Optional[Decimal]] = mapped_column(Numeric(10, 4), nullable=True)
    debt_to_equity: Mapped[Optional[Decimal]] = mapped_column(Numeric(12, 4), nullable=True)
    dividend_yield_pct: Mapped[Optional[Decimal]] = mapped_column(Numeric(10, 4), nullable=True)
    operating_margin_pct: Mapped[Optional[Decimal]] = mapped_column(Numeric(10, 4), nullable=True)
    net_margin_pct: Mapped[Optional[Decimal]] = mapped_column(Numeric(10, 4), nullable=True)
    revenue_growth_pct: Mapped[Optional[Decimal]] = mapped_column(Numeric(10, 4), nullable=True)
    profit_growth_pct: Mapped[Optional[Decimal]] = mapped_column(Numeric(10, 4), nullable=True)
    free_cash_flow_cr: Mapped[Optional[Decimal]] = mapped_column(Numeric(18, 2), nullable=True)
    book_value: Mapped[Optional[Decimal]] = mapped_column(Numeric(14, 4), nullable=True)
    face_value: Mapped[Optional[Decimal]] = mapped_column(Numeric(10, 2), nullable=True)
    reporting_period: Mapped[str] = mapped_column(String(40), nullable=False, default="TTM FY26")
    source_name: Mapped[str] = mapped_column(String(120), nullable=False, default="SmartMoney Demo Fixture")
    is_demo: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, onupdate=utc_now, nullable=False)


class MarketFinancialStatement(Base):
    __tablename__ = "market_financial_statements"
    __table_args__ = (
        UniqueConstraint("instrument_id", "statement_type", "period_type", "period_label", name="uq_market_fin_stmt"),
    )

    id: Mapped[int] = mapped_column(PKInt, primary_key=True, autoincrement=True)
    instrument_id: Mapped[int] = mapped_column(ForeignKey("market_instruments.id", ondelete="CASCADE"), nullable=False, index=True)
    statement_type: Mapped[str] = mapped_column(String(30), nullable=False)  # pnl|balance_sheet|cash_flow
    period_type: Mapped[str] = mapped_column(String(20), nullable=False)     # annual|quarterly
    period_label: Mapped[str] = mapped_column(String(30), nullable=False)    # FY24, FY25, Q1 FY26, etc.
    period_end_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    currency: Mapped[str] = mapped_column(String(10), nullable=False, default="INR")
    unit_scale: Mapped[str] = mapped_column(String(30), nullable=False, default="INR Crore")
    line_items: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)
    source_name: Mapped[str] = mapped_column(String(120), nullable=False, default="SmartMoney Demo Fixture")
    is_demo: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, nullable=False)


class MarketCorporateAction(Base):
    __tablename__ = "market_corporate_actions"
    __table_args__ = (
        Index("ix_market_corp_inst_date", "instrument_id", "ex_date"),
    )

    id: Mapped[int] = mapped_column(PKInt, primary_key=True, autoincrement=True)
    instrument_id: Mapped[int] = mapped_column(ForeignKey("market_instruments.id", ondelete="CASCADE"), nullable=False)
    action_type: Mapped[str] = mapped_column(String(30), nullable=False)  # dividend|split|bonus|announcement|results
    ex_date: Mapped[date] = mapped_column(Date, nullable=False)
    record_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    details: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    value_text: Mapped[Optional[str]] = mapped_column(String(80), nullable=True)
    source_name: Mapped[str] = mapped_column(String(120), nullable=False, default="SmartMoney Demo Fixture")
    source_url: Mapped[Optional[str]] = mapped_column(String(300), nullable=True)
    is_demo: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, nullable=False)


class MarketWatchlist(Base):
    __tablename__ = "market_watchlists"
    __table_args__ = (
        UniqueConstraint("user_id", "name", name="uq_market_wl_user_name"),
    )

    id: Mapped[int] = mapped_column(PKInt, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(BigInteger, nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(80), nullable=False)
    description: Mapped[Optional[str]] = mapped_column(String(240), nullable=True)
    is_default: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, onupdate=utc_now, nullable=False)

    items: Mapped[list["MarketWatchlistItem"]] = relationship(
        "MarketWatchlistItem", back_populates="watchlist", cascade="all, delete-orphan"
    )


class MarketWatchlistItem(Base):
    __tablename__ = "market_watchlist_items"
    __table_args__ = (
        UniqueConstraint("watchlist_id", "instrument_id", name="uq_market_wli_wl_inst"),
    )

    id: Mapped[int] = mapped_column(PKInt, primary_key=True, autoincrement=True)
    watchlist_id: Mapped[int] = mapped_column(ForeignKey("market_watchlists.id", ondelete="CASCADE"), nullable=False, index=True)
    instrument_id: Mapped[int] = mapped_column(ForeignKey("market_instruments.id", ondelete="CASCADE"), nullable=False)
    alert_above: Mapped[Optional[Decimal]] = mapped_column(Numeric(18, 4), nullable=True)
    alert_below: Mapped[Optional[Decimal]] = mapped_column(Numeric(18, 4), nullable=True)
    notes: Mapped[Optional[str]] = mapped_column(String(240), nullable=True)
    added_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, nullable=False)

    watchlist: Mapped[MarketWatchlist] = relationship("MarketWatchlist", back_populates="items")
    instrument: Mapped[MarketInstrument] = relationship("MarketInstrument")


class MarketSavedScreener(Base):
    __tablename__ = "market_saved_screeners"
    __table_args__ = (
        UniqueConstraint("user_id", "name", name="uq_market_scr_user_name"),
    )

    id: Mapped[int] = mapped_column(PKInt, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(BigInteger, nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    filters_json: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)
    sort_by: Mapped[Optional[str]] = mapped_column(String(40), nullable=True)
    sort_dir: Mapped[Optional[str]] = mapped_column(String(10), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, onupdate=utc_now, nullable=False)


class MarketPortfolio(Base):
    __tablename__ = "market_portfolios"
    __table_args__ = (
        UniqueConstraint("user_id", name="uq_market_portfolio_user"),
    )

    id: Mapped[int] = mapped_column(PKInt, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(BigInteger, nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(100), nullable=False, default="Virtual Portfolio")
    currency: Mapped[str] = mapped_column(String(10), nullable=False, default="INR")
    initial_cash: Mapped[Decimal] = mapped_column(Numeric(18, 2), nullable=False, default=Decimal("100000.00"))
    cash_balance: Mapped[Decimal] = mapped_column(Numeric(18, 2), nullable=False, default=Decimal("100000.00"))
    realized_pnl: Mapped[Decimal] = mapped_column(Numeric(18, 2), nullable=False, default=Decimal("0.00"))
    total_fees_paid: Mapped[Decimal] = mapped_column(Numeric(18, 2), nullable=False, default=Decimal("0.00"))
    reset_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    is_funded_once: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, onupdate=utc_now, nullable=False)


class MarketHolding(Base):
    __tablename__ = "market_holdings"
    __table_args__ = (
        UniqueConstraint("portfolio_id", "instrument_id", name="uq_market_hold_port_inst"),
    )

    id: Mapped[int] = mapped_column(PKInt, primary_key=True, autoincrement=True)
    portfolio_id: Mapped[int] = mapped_column(ForeignKey("market_portfolios.id", ondelete="CASCADE"), nullable=False, index=True)
    instrument_id: Mapped[int] = mapped_column(ForeignKey("market_instruments.id", ondelete="RESTRICT"), nullable=False)
    quantity: Mapped[Decimal] = mapped_column(Numeric(18, 6), nullable=False, default=Decimal("0"))
    avg_cost: Mapped[Decimal] = mapped_column(Numeric(18, 4), nullable=False, default=Decimal("0"))
    invested_amount: Mapped[Decimal] = mapped_column(Numeric(18, 2), nullable=False, default=Decimal("0"))
    first_bought_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, onupdate=utc_now, nullable=False)

    instrument: Mapped[MarketInstrument] = relationship("MarketInstrument")


class MarketTransaction(Base):
    __tablename__ = "market_transactions"
    __table_args__ = (
        UniqueConstraint("user_id", "idempotency_key", name="uq_market_tx_user_idem"),
        Index("ix_market_tx_port_time", "portfolio_id", "executed_at"),
    )

    id: Mapped[int] = mapped_column(PKInt, primary_key=True, autoincrement=True)
    portfolio_id: Mapped[int] = mapped_column(ForeignKey("market_portfolios.id", ondelete="CASCADE"), nullable=False, index=True)
    user_id: Mapped[int] = mapped_column(BigInteger, nullable=False, index=True)
    instrument_id: Mapped[Optional[int]] = mapped_column(ForeignKey("market_instruments.id", ondelete="RESTRICT"), nullable=True)
    symbol: Mapped[Optional[str]] = mapped_column(String(40), nullable=True)
    tx_type: Mapped[str] = mapped_column(String(20), nullable=False)  # FUND|RESET_FUND|BUY|SELL
    quantity: Mapped[Decimal] = mapped_column(Numeric(18, 6), nullable=False, default=Decimal("0"))
    price: Mapped[Decimal] = mapped_column(Numeric(18, 4), nullable=False, default=Decimal("0"))
    gross_amount: Mapped[Decimal] = mapped_column(Numeric(18, 2), nullable=False, default=Decimal("0"))
    fees: Mapped[Decimal] = mapped_column(Numeric(18, 2), nullable=False, default=Decimal("0"))
    net_cash_delta: Mapped[Decimal] = mapped_column(Numeric(18, 2), nullable=False, default=Decimal("0"))
    realized_pnl: Mapped[Decimal] = mapped_column(Numeric(18, 2), nullable=False, default=Decimal("0"))
    idempotency_key: Mapped[str] = mapped_column(String(100), nullable=False)
    execution_mode: Mapped[str] = mapped_column(String(20), nullable=False, default="SIMULATED")  # SIMULATED|REPLAY
    as_of_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    price_source: Mapped[str] = mapped_column(String(80), nullable=False, default="SmartMoney Demo Fixture")
    note: Mapped[Optional[str]] = mapped_column(String(240), nullable=True)
    executed_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, nullable=False)


class MarketPortfolioSnapshot(Base):
    __tablename__ = "market_portfolio_snapshots"
    __table_args__ = (
        UniqueConstraint("portfolio_id", "snapshot_date", name="uq_market_snap_port_date"),
    )

    id: Mapped[int] = mapped_column(PKInt, primary_key=True, autoincrement=True)
    portfolio_id: Mapped[int] = mapped_column(ForeignKey("market_portfolios.id", ondelete="CASCADE"), nullable=False, index=True)
    snapshot_date: Mapped[date] = mapped_column(Date, nullable=False)
    cash_balance: Mapped[Decimal] = mapped_column(Numeric(18, 2), nullable=False)
    holdings_value: Mapped[Decimal] = mapped_column(Numeric(18, 2), nullable=False)
    total_value: Mapped[Decimal] = mapped_column(Numeric(18, 2), nullable=False)
    invested_amount: Mapped[Decimal] = mapped_column(Numeric(18, 2), nullable=False)
    unrealized_pnl: Mapped[Decimal] = mapped_column(Numeric(18, 2), nullable=False)
    realized_pnl: Mapped[Decimal] = mapped_column(Numeric(18, 2), nullable=False)
    nifty_close: Mapped[Optional[Decimal]] = mapped_column(Numeric(18, 4), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, nullable=False)


class MarketInvestmentJournal(Base):
    __tablename__ = "market_investment_journal"

    id: Mapped[int] = mapped_column(PKInt, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(BigInteger, nullable=False, index=True)
    portfolio_id: Mapped[int] = mapped_column(ForeignKey("market_portfolios.id", ondelete="CASCADE"), nullable=False, index=True)
    transaction_id: Mapped[Optional[int]] = mapped_column(ForeignKey("market_transactions.id", ondelete="SET NULL"), nullable=True)
    symbol: Mapped[str] = mapped_column(String(40), nullable=False, index=True)
    action: Mapped[str] = mapped_column(String(20), nullable=False)  # BUY|SELL|OBSERVE
    reason_category: Mapped[str] = mapped_column(String(40), nullable=False, index=True)
    # fundamentals|news|technical_indicators|long_term_learning|social_media|fomo|personal_research|other
    confidence_level: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)  # 1-5
    thesis_note: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    outcome_pnl: Mapped[Optional[Decimal]] = mapped_column(Numeric(18, 2), nullable=True)
    holding_days: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, nullable=False)


class MarketEconomicEvent(Base):
    __tablename__ = "market_economic_events"
    __table_args__ = (
        Index("ix_market_events_date_cat", "event_date", "category"),
    )

    id: Mapped[int] = mapped_column(PKInt, primary_key=True, autoincrement=True)
    event_key: Mapped[str] = mapped_column(String(80), unique=True, nullable=False, index=True)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    category: Mapped[str] = mapped_column(String(40), nullable=False, index=True)
    # rbi|cpi_wpi|gdp|union_budget|us_fed|employment|ipo|results|dividend|split|bonus|holiday
    country: Mapped[str] = mapped_column(String(10), nullable=False, index=True)  # IN|US|JP|GLOBAL
    importance: Mapped[str] = mapped_column(String(15), nullable=False, default="medium", index=True)  # high|medium|low
    event_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    event_time_utc: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    is_date_verified: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    previous_value: Mapped[Optional[str]] = mapped_column(String(80), nullable=True)
    forecast_value: Mapped[Optional[str]] = mapped_column(String(80), nullable=True)
    actual_value: Mapped[Optional[str]] = mapped_column(String(80), nullable=True)
    before_scenario: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    after_outcome: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    related_symbols: Mapped[Optional[list[str]]] = mapped_column(JSON, nullable=True)
    related_topic: Mapped[Optional[str]] = mapped_column(String(40), nullable=True)
    related_article_id: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    source_name: Mapped[str] = mapped_column(String(120), nullable=False, default="SmartMoney Demo Fixture")
    source_url: Mapped[Optional[str]] = mapped_column(String(300), nullable=True)
    is_demo: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    created_by_user_id: Mapped[Optional[int]] = mapped_column(BigInteger, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, onupdate=utc_now, nullable=False)


class MarketEventReminder(Base):
    __tablename__ = "market_event_reminders"
    __table_args__ = (
        UniqueConstraint("user_id", "event_id", name="uq_market_rem_user_event"),
    )

    id: Mapped[int] = mapped_column(PKInt, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(BigInteger, nullable=False, index=True)
    event_id: Mapped[int] = mapped_column(ForeignKey("market_economic_events.id", ondelete="CASCADE"), nullable=False)
    remind_before_minutes: Mapped[int] = mapped_column(Integer, nullable=False, default=60)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, nullable=False)


class MarketMovementAnalysis(Base):
    __tablename__ = "market_movement_analysis"
    __table_args__ = (
        Index("ix_market_detective_sym_date", "symbol", "analysis_date"),
    )

    id: Mapped[int] = mapped_column(PKInt, primary_key=True, autoincrement=True)
    symbol: Mapped[str] = mapped_column(String(40), nullable=False, index=True)
    benchmark_symbol: Mapped[str] = mapped_column(String(40), nullable=False)
    analysis_date: Mapped[date] = mapped_column(Date, nullable=False)
    stock_return_pct: Mapped[Optional[Decimal]] = mapped_column(Numeric(10, 4), nullable=True)
    benchmark_return_pct: Mapped[Optional[Decimal]] = mapped_column(Numeric(10, 4), nullable=True)
    sector_return_pct: Mapped[Optional[Decimal]] = mapped_column(Numeric(10, 4), nullable=True)
    relative_to_benchmark_pp: Mapped[Optional[Decimal]] = mapped_column(Numeric(10, 4), nullable=True)
    relative_to_sector_pp: Mapped[Optional[Decimal]] = mapped_column(Numeric(10, 4), nullable=True)
    volume_ratio: Mapped[Optional[Decimal]] = mapped_column(Numeric(10, 4), nullable=True)
    evidence_json: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)
    ai_summary_json: Mapped[Optional[dict[str, Any]]] = mapped_column(JSON, nullable=True)
    data_cut_off_date: Mapped[date] = mapped_column(Date, nullable=False)
    is_demo: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, nullable=False)


class MarketDataCache(Base):
    __tablename__ = "market_data_cache"

    id: Mapped[int] = mapped_column(PKInt, primary_key=True, autoincrement=True)
    cache_key: Mapped[str] = mapped_column(String(160), unique=True, nullable=False, index=True)
    payload_json: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)
    source_name: Mapped[str] = mapped_column(String(80), nullable=False, default="SmartMoney Cache")
    expires_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, onupdate=utc_now, nullable=False)
