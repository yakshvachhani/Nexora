"""Parameterized SQLAlchemy repository helpers for market_* tables."""
from __future__ import annotations

from datetime import date, timedelta
from typing import Any, Optional

from sqlalchemy import desc, select
from sqlalchemy.orm import Session, joinedload

from backend.models.market import (
    MarketCompany,
    MarketCorporateAction,
    MarketCurrentQuote,
    MarketDataCache,
    MarketFinancialStatement,
    MarketFundamental,
    MarketHistoricalPrice,
    MarketInstrument,
    MarketSector,
)
from backend.utils.formatting import utc_now


def get_instrument_by_symbol(db: Session, symbol: str) -> Optional[MarketInstrument]:
    sym = symbol.strip().upper()
    stmt = (
        select(MarketInstrument)
        .options(
            joinedload(MarketInstrument.sector),
            joinedload(MarketInstrument.company),
            joinedload(MarketInstrument.quote),
        )
        .where(MarketInstrument.symbol == sym, MarketInstrument.is_active.is_(True))
    )
    return db.scalar(stmt)


def list_instruments_by_types(db: Session, types: list[str]) -> list[MarketInstrument]:
    stmt = (
        select(MarketInstrument)
        .options(
            joinedload(MarketInstrument.sector),
            joinedload(MarketInstrument.company),
            joinedload(MarketInstrument.quote),
        )
        .where(MarketInstrument.instrument_type.in_(types), MarketInstrument.is_active.is_(True))
        .order_by(MarketInstrument.symbol.asc())
    )
    return list(db.scalars(stmt).unique().all())


def list_equities_with_fundamentals(db: Session) -> list[tuple[MarketInstrument, Optional[MarketCompany], Optional[MarketCurrentQuote], Optional[MarketFundamental], Optional[MarketSector]]]:
    stmt = (
        select(MarketInstrument, MarketCompany, MarketCurrentQuote, MarketFundamental, MarketSector)
        .outerjoin(MarketCompany, MarketCompany.instrument_id == MarketInstrument.id)
        .outerjoin(MarketCurrentQuote, MarketCurrentQuote.instrument_id == MarketInstrument.id)
        .outerjoin(MarketFundamental, MarketFundamental.instrument_id == MarketInstrument.id)
        .outerjoin(MarketSector, MarketSector.id == MarketInstrument.sector_id)
        .where(MarketInstrument.instrument_type == "equity", MarketInstrument.is_active.is_(True))
        .order_by(MarketInstrument.symbol.asc())
    )
    return list(db.execute(stmt).all())


def get_history(
    db: Session,
    instrument_id: int,
    start_date: Optional[date] = None,
    end_date: Optional[date] = None,
    limit: Optional[int] = None,
) -> list[MarketHistoricalPrice]:
    stmt = select(MarketHistoricalPrice).where(MarketHistoricalPrice.instrument_id == instrument_id)
    if start_date is not None:
        stmt = stmt.where(MarketHistoricalPrice.trade_date >= start_date)
    if end_date is not None:
        stmt = stmt.where(MarketHistoricalPrice.trade_date <= end_date)
    if limit is not None:
        sub = stmt.order_by(desc(MarketHistoricalPrice.trade_date)).limit(limit).subquery()
        outer = select(MarketHistoricalPrice).join(sub, MarketHistoricalPrice.id == sub.c.id).order_by(MarketHistoricalPrice.trade_date.asc())
        return list(db.scalars(outer).all())
    stmt = stmt.order_by(MarketHistoricalPrice.trade_date.asc())
    return list(db.scalars(stmt).all())


def get_fundamental(db: Session, instrument_id: int) -> Optional[MarketFundamental]:
    return db.scalar(select(MarketFundamental).where(MarketFundamental.instrument_id == instrument_id))


def get_financial_statements(db: Session, instrument_id: int) -> list[MarketFinancialStatement]:
    stmt = (
        select(MarketFinancialStatement)
        .where(MarketFinancialStatement.instrument_id == instrument_id)
        .order_by(MarketFinancialStatement.period_type.asc(), MarketFinancialStatement.period_end_date.asc())
    )
    return list(db.scalars(stmt).all())


def get_corporate_actions(db: Session, instrument_id: int, up_to_date: Optional[date] = None) -> list[MarketCorporateAction]:
    stmt = select(MarketCorporateAction).where(MarketCorporateAction.instrument_id == instrument_id)
    if up_to_date is not None:
        stmt = stmt.where(MarketCorporateAction.ex_date <= up_to_date)
    stmt = stmt.order_by(desc(MarketCorporateAction.ex_date))
    return list(db.scalars(stmt).all())


def get_cache(db: Session, cache_key: str) -> Optional[dict[str, Any]]:
    row = db.scalar(select(MarketDataCache).where(MarketDataCache.cache_key == cache_key))
    if not row or row.expires_at < utc_now():
        return None
    return row.payload_json


def set_cache(db: Session, cache_key: str, payload: dict[str, Any], ttl_seconds: int = 300, source_name: str = "SmartMoney Cache") -> None:
    row = db.scalar(select(MarketDataCache).where(MarketDataCache.cache_key == cache_key))
    exp = utc_now() + timedelta(seconds=ttl_seconds)
    if row:
        row.payload_json = payload
        row.expires_at = exp
        row.source_name = source_name
    else:
        db.add(MarketDataCache(cache_key=cache_key, payload_json=payload, source_name=source_name, expires_at=exp))
    db.commit()
