"""Transactional virtual Paper Portfolio & Investment Journal service.

Guarantees:
- ₹1,00,000.00 virtual cash granted exactly once per user (ledger FUND entry).
- DECIMAL arithmetic with explicit rounding (q2/q4/q6).
- Row locks (SELECT ... FOR UPDATE on MySQL; serialized write lock on SQLite).
- Per-user idempotency keys preventing double execution on retried requests.
- Server-selected execution prices (never trusts client-supplied price).
- Historical replay hides future quotes & events after `as_of_date`.
- Perfect ledger reconciliation: SUM(net_cash_delta) == portfolio.cash_balance.
- Anonymized journal statistics for Member 2 AI feedback (zero identities or raw notes).
"""
from __future__ import annotations

import threading
import uuid
from collections import Counter
from datetime import date, timedelta
from decimal import Decimal
from typing import Any, Optional

from sqlalchemy import desc, func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, joinedload

from backend.config import get_settings
from backend.models.market import (
    MarketHistoricalPrice,
    MarketHolding,
    MarketInstrument,
    MarketInvestmentJournal,
    MarketPortfolio,
    MarketPortfolioSnapshot,
    MarketTransaction,
)
from backend.repositories import market_repo
from backend.services.fixtures import DEMO_SOURCE
from backend.utils.envelopes import MarketAPIError
from backend.utils.formatting import dec_to_float, iso_utc, q2, q4, q6, utc_now

# Process-level guard used alongside DB row locks (ensures strict serialization on SQLite tests)
_SQLITE_TX_LOCK = threading.Lock()


def _initial_cash() -> Decimal:
    return q2(get_settings().paper_initial_cash)


def _brokerage_rate() -> Decimal:
    return Decimal(str(get_settings().paper_brokerage_rate))


def _stt_sell_rate() -> Decimal:
    return Decimal(str(get_settings().paper_stt_sell_rate))


def _lock_portfolio_stmt(user_id: int, dialect_name: str):
    stmt = select(MarketPortfolio).where(MarketPortfolio.user_id == user_id)
    if dialect_name in ("mysql", "postgresql"):
        stmt = stmt.with_for_update()
    return stmt


def get_or_create_portfolio(db: Session, user_id: int, lock: bool = False) -> MarketPortfolio:
    dialect = db.bind.dialect.name if db.bind else "sqlite"
    stmt = _lock_portfolio_stmt(user_id, dialect) if lock else select(MarketPortfolio).where(MarketPortfolio.user_id == user_id)
    portfolio = db.scalar(stmt)
    if portfolio:
        return portfolio

    init_cash = _initial_cash()
    portfolio = MarketPortfolio(
        user_id=user_id,
        name="SmartMoney Virtual Portfolio",
        currency="INR",
        initial_cash=init_cash,
        cash_balance=init_cash,
        realized_pnl=Decimal("0.00"),
        total_fees_paid=Decimal("0.00"),
        reset_count=0,
        is_funded_once=True,
    )
    try:
        db.add(portfolio)
        db.flush()
        db.add(
            MarketTransaction(
                portfolio_id=portfolio.id,
                user_id=user_id,
                instrument_id=None,
                symbol=None,
                tx_type="FUND",
                quantity=Decimal("0"),
                price=Decimal("0"),
                gross_amount=init_cash,
                fees=Decimal("0.00"),
                net_cash_delta=init_cash,
                realized_pnl=Decimal("0.00"),
                idempotency_key=f"initial-fund-user-{user_id}",
                execution_mode="SIMULATED",
                price_source="SmartMoney Virtual Funding",
                note="One-time ₹1,00,000.00 virtual starting cash grant.",
            )
        )
        db.commit()
        db.refresh(portfolio)
        return portfolio
    except IntegrityError:
        db.rollback()
        existing = db.scalar(stmt)
        if existing:
            return existing
        raise


def _resolve_execution_price(
    db: Session,
    inst: MarketInstrument,
    as_of_date: Optional[date] = None,
) -> tuple[Decimal, str, str, Optional[date]]:
    """Server-side execution price resolution. Rejects missing/stale/unsupported prices."""
    settings = get_settings()
    if not inst.is_tradable_paper or inst.instrument_type != "equity":
        raise MarketAPIError(
            "UNSUPPORTED_INSTRUMENT",
            f"{inst.symbol} is not eligible for virtual equity paper trading.",
            status_code=400,
        )

    if as_of_date is not None:
        bar = db.scalar(
            select(MarketHistoricalPrice)
            .where(
                MarketHistoricalPrice.instrument_id == inst.id,
                MarketHistoricalPrice.trade_date <= as_of_date,
            )
            .order_by(desc(MarketHistoricalPrice.trade_date))
            .limit(1)
        )
        if not bar or bar.close_price is None or bar.close_price <= 0:
            raise MarketAPIError(
                "PRICE_UNAVAILABLE",
                f"No valid simulated historical price for {inst.symbol} on or before {as_of_date.isoformat()}.",
                status_code=422,
            )
        return q4(bar.close_price), "REPLAY", f"{bar.source_name} (replay {bar.trade_date.isoformat()})", bar.trade_date

    quote = inst.quote
    if not quote or quote.last_price is None or quote.last_price <= 0:
        raise MarketAPIError(
            "PRICE_UNAVAILABLE",
            f"Execution price is currently unavailable for {inst.symbol}.",
            status_code=422,
        )

    if quote.is_demo and not settings.paper_allow_demo_execution:
        raise MarketAPIError(
            "DEMO_EXECUTION_DISABLED",
            "Simulated demo price execution is disabled in this environment.",
            status_code=403,
        )

    # Check staleness for non-demo live quotes strictly
    if not quote.is_demo:
        age_minutes = (utc_now() - quote.quote_timestamp).total_seconds() / 60.0
        if age_minutes > settings.paper_max_quote_age_minutes:
            raise MarketAPIError(
                "STALE_PRICE",
                f"Quote for {inst.symbol} is stale ({int(age_minutes)} min old). Order rejected.",
                status_code=422,
            )

    return q4(quote.last_price), "SIMULATED", quote.source_name or DEMO_SOURCE, None


def _compute_fees(tx_type: str, gross: Decimal) -> Decimal:
    brokerage = q2(gross * _brokerage_rate())
    stt = q2(gross * _stt_sell_rate()) if tx_type == "SELL" else Decimal("0.00")
    return q2(brokerage + stt)


def _serialize_tx(tx: MarketTransaction, idempotent_replay: bool = False) -> dict[str, Any]:
    return {
        "id": tx.id,
        "symbol": tx.symbol,
        "tx_type": tx.tx_type,
        "quantity": dec_to_float(tx.quantity, 4),
        "price": dec_to_float(tx.price, 4),
        "gross_amount": dec_to_float(tx.gross_amount, 2),
        "fees": dec_to_float(tx.fees, 2),
        "net_cash_delta": dec_to_float(tx.net_cash_delta, 2),
        "realized_pnl": dec_to_float(tx.realized_pnl, 2),
        "idempotency_key": tx.idempotency_key,
        "idempotent_replay": idempotent_replay,
        "execution_mode": tx.execution_mode,
        "as_of_date": tx.as_of_date.isoformat() if tx.as_of_date else None,
        "price_source": tx.price_source,
        "note": tx.note,
        "executed_at": iso_utc(tx.executed_at),
    }


def _reconcile_cash(db: Session, portfolio: MarketPortfolio) -> dict[str, Any]:
    ledger_sum = db.scalar(
        select(func.coalesce(func.sum(MarketTransaction.net_cash_delta), 0)).where(
            MarketTransaction.portfolio_id == portfolio.id
        )
    )
    ledger_cash = q2(ledger_sum or 0)
    stored_cash = q2(portfolio.cash_balance)
    diff = q2(stored_cash - ledger_cash)
    return {
        "stored_cash_balance": dec_to_float(stored_cash, 2),
        "ledger_sum_net_cash_delta": dec_to_float(ledger_cash, 2),
        "discrepancy": dec_to_float(diff, 2),
        "is_reconciled": diff == Decimal("0.00"),
    }


def _record_snapshot(db: Session, portfolio: MarketPortfolio, snap_date: date) -> None:
    holdings = list(
        db.scalars(
            select(MarketHolding)
            .options(joinedload(MarketHolding.instrument).joinedload(MarketInstrument.quote))
            .where(MarketHolding.portfolio_id == portfolio.id, MarketHolding.quantity > 0)
        ).unique().all()
    )
    h_val = Decimal("0.00")
    inv_amt = Decimal("0.00")
    for h in holdings:
        p = q4(h.instrument.quote.last_price) if (h.instrument.quote and h.instrument.quote.last_price) else h.avg_cost
        h_val += q2(h.quantity * p)
        inv_amt += q2(h.invested_amount)
    unreal = q2(h_val - inv_amt)
    total = q2(portfolio.cash_balance + h_val)

    nifty_inst = market_repo.get_instrument_by_symbol(db, "^NSEI")
    nifty_close = nifty_inst.quote.last_price if (nifty_inst and nifty_inst.quote) else None

    existing = db.scalar(
        select(MarketPortfolioSnapshot).where(
            MarketPortfolioSnapshot.portfolio_id == portfolio.id,
            MarketPortfolioSnapshot.snapshot_date == snap_date,
        )
    )
    if existing:
        existing.cash_balance = q2(portfolio.cash_balance)
        existing.holdings_value = h_val
        existing.total_value = total
        existing.invested_amount = inv_amt
        existing.unrealized_pnl = unreal
        existing.realized_pnl = q2(portfolio.realized_pnl)
        existing.nifty_close = nifty_close
    else:
        db.add(
            MarketPortfolioSnapshot(
                portfolio_id=portfolio.id,
                snapshot_date=snap_date,
                cash_balance=q2(portfolio.cash_balance),
                holdings_value=h_val,
                total_value=total,
                invested_amount=inv_amt,
                unrealized_pnl=unreal,
                realized_pnl=q2(portfolio.realized_pnl),
                nifty_close=nifty_close,
            )
        )


def execute_buy(
    db: Session,
    user_id: int,
    symbol: str,
    quantity: Decimal,
    idempotency_key: Optional[str] = None,
    as_of_date: Optional[date] = None,
    note: Optional[str] = None,
    journal_data: Optional[dict[str, Any]] = None,
) -> dict[str, Any]:
    qty = q6(quantity)
    if qty <= 0:
        raise MarketAPIError("INVALID_QUANTITY", "Order quantity must be strictly positive.", status_code=400)
    idem_key = (idempotency_key or f"buy-{uuid.uuid4()}").strip()

    def _run() -> dict[str, Any]:
        # Check idempotency FIRST before creating or mutating state
        dup = db.scalar(
            select(MarketTransaction).where(
                MarketTransaction.user_id == user_id,
                MarketTransaction.idempotency_key == idem_key,
            )
        )
        if dup:
            return _serialize_tx(dup, idempotent_replay=True)

        portfolio = get_or_create_portfolio(db, user_id, lock=True)
        inst = market_repo.get_instrument_by_symbol(db, symbol)
        if not inst:
            raise MarketAPIError("INSTRUMENT_NOT_FOUND", f"Instrument '{symbol.upper()}' was not found.", status_code=404)

        exec_price, mode, price_src, eff_date = _resolve_execution_price(db, inst, as_of_date=as_of_date)
        gross = q2(qty * exec_price)
        fees = _compute_fees("BUY", gross)
        total_debit = q2(gross + fees)

        if q2(portfolio.cash_balance) < total_debit:
            raise MarketAPIError(
                "INSUFFICIENT_CASH",
                f"Insufficient virtual cash. Required ₹{total_debit:.2f} (incl. ₹{fees:.2f} simulated fees), available ₹{q2(portfolio.cash_balance):.2f}.",
                status_code=400,
            )

        holding = db.scalar(
            select(MarketHolding).where(
                MarketHolding.portfolio_id == portfolio.id,
                MarketHolding.instrument_id == inst.id,
            )
        )
        if holding:
            new_qty = q6(holding.quantity + qty)
            new_invested = q2(holding.invested_amount + gross)
            holding.quantity = new_qty
            holding.invested_amount = new_invested
            holding.avg_cost = q4(new_invested / new_qty)
            if not holding.first_bought_at:
                holding.first_bought_at = utc_now()
        else:
            holding = MarketHolding(
                portfolio_id=portfolio.id,
                instrument_id=inst.id,
                quantity=qty,
                avg_cost=exec_price,
                invested_amount=gross,
                first_bought_at=utc_now(),
            )
            db.add(holding)

        portfolio.cash_balance = q2(portfolio.cash_balance - total_debit)
        portfolio.total_fees_paid = q2(portfolio.total_fees_paid + fees)

        tx = MarketTransaction(
            portfolio_id=portfolio.id,
            user_id=user_id,
            instrument_id=inst.id,
            symbol=inst.symbol,
            tx_type="BUY",
            quantity=qty,
            price=exec_price,
            gross_amount=gross,
            fees=fees,
            net_cash_delta=q2(-total_debit),
            realized_pnl=Decimal("0.00"),
            idempotency_key=idem_key,
            execution_mode=mode,
            as_of_date=eff_date,
            price_source=price_src,
            note=note,
        )
        db.add(tx)
        db.flush()

        if journal_data and journal_data.get("reason_category"):
            db.add(
                MarketInvestmentJournal(
                    user_id=user_id,
                    portfolio_id=portfolio.id,
                    transaction_id=tx.id,
                    symbol=inst.symbol,
                    action="BUY",
                    reason_category=journal_data["reason_category"],
                    confidence_level=journal_data.get("confidence_level"),
                    thesis_note=journal_data.get("thesis_note"),
                )
            )

        _record_snapshot(db, portfolio, eff_date or utc_now().date())
        db.commit()
        db.refresh(tx)
        return _serialize_tx(tx, idempotent_replay=False)

    dialect = db.bind.dialect.name if db.bind else "sqlite"
    if dialect == "sqlite":
        with _SQLITE_TX_LOCK:
            return _run()
    return _run()


def execute_sell(
    db: Session,
    user_id: int,
    symbol: str,
    quantity: Decimal,
    idempotency_key: Optional[str] = None,
    as_of_date: Optional[date] = None,
    note: Optional[str] = None,
    journal_data: Optional[dict[str, Any]] = None,
) -> dict[str, Any]:
    qty = q6(quantity)
    if qty <= 0:
        raise MarketAPIError("INVALID_QUANTITY", "Order quantity must be strictly positive.", status_code=400)
    idem_key = (idempotency_key or f"sell-{uuid.uuid4()}").strip()

    def _run() -> dict[str, Any]:
        dup = db.scalar(
            select(MarketTransaction).where(
                MarketTransaction.user_id == user_id,
                MarketTransaction.idempotency_key == idem_key,
            )
        )
        if dup:
            return _serialize_tx(dup, idempotent_replay=True)

        portfolio = get_or_create_portfolio(db, user_id, lock=True)
        inst = market_repo.get_instrument_by_symbol(db, symbol)
        if not inst:
            raise MarketAPIError("INSTRUMENT_NOT_FOUND", f"Instrument '{symbol.upper()}' was not found.", status_code=404)

        holding = db.scalar(
            select(MarketHolding).where(
                MarketHolding.portfolio_id == portfolio.id,
                MarketHolding.instrument_id == inst.id,
            )
        )
        if not holding or holding.quantity < qty:
            avail = dec_to_float(holding.quantity, 4) if holding else 0
            raise MarketAPIError(
                "INSUFFICIENT_HOLDINGS",
                f"Cannot sell {qty} shares of {inst.symbol}; only {avail} shares held.",
                status_code=400,
            )

        exec_price, mode, price_src, eff_date = _resolve_execution_price(db, inst, as_of_date=as_of_date)
        gross = q2(qty * exec_price)
        fees = _compute_fees("SELL", gross)
        net_credit = q2(gross - fees)

        # Average-cost basis relief
        cost_basis_sold = q2(qty * holding.avg_cost)
        realized = q2(net_credit - cost_basis_sold)

        remaining_qty = q6(holding.quantity - qty)
        holding_days = None
        if holding.first_bought_at:
            holding_days = max(0, (utc_now() - holding.first_bought_at).days)

        if remaining_qty == 0:
            db.delete(holding)
        else:
            holding.quantity = remaining_qty
            holding.invested_amount = q2(max(Decimal("0.00"), holding.invested_amount - cost_basis_sold))
            holding.avg_cost = q4(holding.invested_amount / remaining_qty)

        portfolio.cash_balance = q2(portfolio.cash_balance + net_credit)
        portfolio.realized_pnl = q2(portfolio.realized_pnl + realized)
        portfolio.total_fees_paid = q2(portfolio.total_fees_paid + fees)

        tx = MarketTransaction(
            portfolio_id=portfolio.id,
            user_id=user_id,
            instrument_id=inst.id,
            symbol=inst.symbol,
            tx_type="SELL",
            quantity=qty,
            price=exec_price,
            gross_amount=gross,
            fees=fees,
            net_cash_delta=net_credit,
            realized_pnl=realized,
            idempotency_key=idem_key,
            execution_mode=mode,
            as_of_date=eff_date,
            price_source=price_src,
            note=note,
        )
        db.add(tx)
        db.flush()

        if journal_data and journal_data.get("reason_category"):
            db.add(
                MarketInvestmentJournal(
                    user_id=user_id,
                    portfolio_id=portfolio.id,
                    transaction_id=tx.id,
                    symbol=inst.symbol,
                    action="SELL",
                    reason_category=journal_data["reason_category"],
                    confidence_level=journal_data.get("confidence_level"),
                    thesis_note=journal_data.get("thesis_note"),
                    outcome_pnl=realized,
                    holding_days=holding_days,
                )
            )

        _record_snapshot(db, portfolio, eff_date or utc_now().date())
        db.commit()
        db.refresh(tx)
        return _serialize_tx(tx, idempotent_replay=False)

    dialect = db.bind.dialect.name if db.bind else "sqlite"
    if dialect == "sqlite":
        with _SQLITE_TX_LOCK:
            return _run()
    return _run()


def reset_portfolio(db: Session, user_id: int, confirm: bool) -> dict[str, Any]:
    if not confirm:
        raise MarketAPIError(
            "RESET_CONFIRMATION_REQUIRED",
            "Reset requires explicit confirmation (confirm: true).",
            status_code=400,
        )

    def _run() -> dict[str, Any]:
        portfolio = get_or_create_portfolio(db, user_id, lock=True)
        old_cash = q2(portfolio.cash_balance)
        reset_tag = uuid.uuid4().hex[:10]
        # Remove holdings
        holdings = list(db.scalars(select(MarketHolding).where(MarketHolding.portfolio_id == portfolio.id)).all())
        for h in holdings:
            db.delete(h)

        # Ledger-preserving reset entries so SUM(net_cash_delta) remains strictly reconciled
        if old_cash != Decimal("0.00"):
            db.add(
                MarketTransaction(
                    portfolio_id=portfolio.id,
                    user_id=user_id,
                    instrument_id=None,
                    symbol=None,
                    tx_type="RESET_CLEAR",
                    quantity=Decimal("0"),
                    price=Decimal("0"),
                    gross_amount=abs(old_cash),
                    fees=Decimal("0.00"),
                    net_cash_delta=q2(-old_cash),
                    realized_pnl=Decimal("0.00"),
                    idempotency_key=f"reset-clear-{user_id}-{reset_tag}",
                    execution_mode="SIMULATED",
                    price_source="SmartMoney Virtual Reset",
                    note="Cleared prior virtual cash balance upon confirmed reset.",
                )
            )
        init_cash = _initial_cash()
        db.add(
            MarketTransaction(
                portfolio_id=portfolio.id,
                user_id=user_id,
                instrument_id=None,
                symbol=None,
                tx_type="RESET_FUND",
                quantity=Decimal("0"),
                price=Decimal("0"),
                gross_amount=init_cash,
                fees=Decimal("0.00"),
                net_cash_delta=init_cash,
                realized_pnl=Decimal("0.00"),
                idempotency_key=f"reset-fund-{user_id}-{reset_tag}",
                execution_mode="SIMULATED",
                price_source="SmartMoney Virtual Reset",
                note="Restored ₹1,00,000.00 virtual starting cash after confirmed reset.",
            )
        )
        portfolio.cash_balance = init_cash
        portfolio.initial_cash = init_cash
        portfolio.realized_pnl = Decimal("0.00")
        portfolio.total_fees_paid = Decimal("0.00")
        portfolio.reset_count += 1
        db.commit()
        return get_portfolio_view(db, user_id)

    dialect = db.bind.dialect.name if db.bind else "sqlite"
    if dialect == "sqlite":
        with _SQLITE_TX_LOCK:
            return _run()
    return _run()


def get_portfolio_view(db: Session, user_id: int, as_of_date: Optional[date] = None) -> dict[str, Any]:
    portfolio = get_or_create_portfolio(db, user_id)
    holdings = list(
        db.scalars(
            select(MarketHolding)
            .options(
                joinedload(MarketHolding.instrument).joinedload(MarketInstrument.quote),
                joinedload(MarketHolding.instrument).joinedload(MarketInstrument.sector),
            )
            .where(MarketHolding.portfolio_id == portfolio.id, MarketHolding.quantity > 0)
        ).unique().all()
    )

    holding_rows: list[dict[str, Any]] = []
    holdings_val = Decimal("0.00")
    invested_total = Decimal("0.00")
    sector_totals: dict[str, Decimal] = {}

    for h in holdings:
        inst = h.instrument
        if as_of_date is not None:
            hist = db.scalar(
                select(MarketHistoricalPrice)
                .where(MarketHistoricalPrice.instrument_id == inst.id, MarketHistoricalPrice.trade_date <= as_of_date)
                .order_by(desc(MarketHistoricalPrice.trade_date))
                .limit(1)
            )
            cur_price = q4(hist.close_price) if hist else h.avg_cost
        else:
            cur_price = q4(inst.quote.last_price) if (inst.quote and inst.quote.last_price) else h.avg_cost

        mkt_val = q2(h.quantity * cur_price)
        inv_amt = q2(h.invested_amount)
        unr_pnl = q2(mkt_val - inv_amt)
        unr_pct = q2((unr_pnl / inv_amt) * Decimal("100")) if inv_amt > 0 else Decimal("0.00")
        holdings_val += mkt_val
        invested_total += inv_amt

        sec_code = inst.sector.code if inst.sector else "OTHER"
        sector_totals[sec_code] = sector_totals.get(sec_code, Decimal("0.00")) + mkt_val

        holding_rows.append({
            "symbol": inst.symbol,
            "name": inst.name,
            "short_name": inst.short_name or inst.name,
            "sector": sec_code,
            "quantity": dec_to_float(h.quantity, 4),
            "avg_cost": dec_to_float(h.avg_cost, 2),
            "current_price": dec_to_float(cur_price, 2),
            "invested_amount": dec_to_float(inv_amt, 2),
            "market_value": dec_to_float(mkt_val, 2),
            "unrealized_pnl": dec_to_float(unr_pnl, 2),
            "unrealized_pnl_pct": dec_to_float(unr_pct, 2),
            "weight_pct": None,  # filled below
        })

    total_value = q2(portfolio.cash_balance + holdings_val)
    unrealized_total = q2(holdings_val - invested_total)
    total_return_abs = q2(total_value - portfolio.initial_cash)
    total_return_pct = q2((total_return_abs / portfolio.initial_cash) * Decimal("100")) if portfolio.initial_cash > 0 else Decimal("0.00")

    for r in holding_rows:
        r["weight_pct"] = round((r["market_value"] / float(total_value)) * 100, 2) if total_value > 0 else 0.0

    # Sector allocation & concentration (HHI)
    allocation = [
        {"sector": sec, "market_value": dec_to_float(val, 2), "weight_pct": round((float(val) / float(total_value)) * 100, 2) if total_value > 0 else 0.0}
        for sec, val in sorted(sector_totals.items(), key=lambda x: x[1], reverse=True)
    ]
    if portfolio.cash_balance > 0:
        allocation.append({
            "sector": "CASH",
            "market_value": dec_to_float(portfolio.cash_balance, 2),
            "weight_pct": round((float(portfolio.cash_balance) / float(total_value)) * 100, 2) if total_value > 0 else 0.0,
        })

    eq_weights = [(r["market_value"] / float(holdings_val)) * 100 for r in holding_rows] if holdings_val > 0 else []
    max_single_pct = round(max([r["weight_pct"] for r in holding_rows], default=0.0), 2)
    hhi = round(sum(w * w for w in eq_weights), 1) if eq_weights else 0.0
    if not holding_rows:
        div_label = "Uninvested (100% Cash)"
    elif len(holding_rows) >= 5 and hhi < 2500:
        div_label = "Well Diversified"
    elif len(holding_rows) >= 3 and hhi < 4000:
        div_label = "Moderately Diversified"
    else:
        div_label = "Concentrated"

    # Performance curve vs NIFTY 50 (base 100)
    snaps_q = select(MarketPortfolioSnapshot).where(MarketPortfolioSnapshot.portfolio_id == portfolio.id)
    if as_of_date is not None:
        snaps_q = snaps_q.where(MarketPortfolioSnapshot.snapshot_date <= as_of_date)
    snaps = list(db.scalars(snaps_q.order_by(MarketPortfolioSnapshot.snapshot_date.asc())).all())
    perf_series: list[dict[str, Any]] = []
    if snaps:
        p0 = float(snaps[0].total_value) or 100000.0
        n0 = float(snaps[0].nifty_close) if snaps[0].nifty_close else None
        for s in snaps:
            perf_series.append({
                "date": s.snapshot_date.isoformat(),
                "total_value": dec_to_float(s.total_value, 2),
                "portfolio_index": round((float(s.total_value) / p0) * 100, 2),
                "nifty_index": round((float(s.nifty_close) / n0) * 100, 2) if (n0 and s.nifty_close) else None,
            })

    return {
        "portfolio_id": portfolio.id,
        "name": portfolio.name,
        "currency": portfolio.currency,
        "mode": "REPLAY" if as_of_date else "SIMULATED",
        "as_of_date": as_of_date.isoformat() if as_of_date else None,
        "summary": {
            "initial_cash": dec_to_float(portfolio.initial_cash, 2),
            "cash_balance": dec_to_float(portfolio.cash_balance, 2),
            "invested_amount": dec_to_float(invested_total, 2),
            "holdings_value": dec_to_float(holdings_val, 2),
            "total_value": dec_to_float(total_value, 2),
            "unrealized_pnl": dec_to_float(unrealized_total, 2),
            "realized_pnl": dec_to_float(portfolio.realized_pnl, 2),
            "total_return_abs": dec_to_float(total_return_abs, 2),
            "total_return_pct": dec_to_float(total_return_pct, 2),
            "total_fees_paid": dec_to_float(portfolio.total_fees_paid, 2),
            "reset_count": portfolio.reset_count,
            "is_funded_once": bool(portfolio.is_funded_once),
        },
        "holdings": sorted(holding_rows, key=lambda x: x["market_value"], reverse=True),
        "sector_allocation": allocation,
        "diversification": {
            "positions_count": len(holding_rows),
            "sectors_count": len(sector_totals),
            "max_single_position_pct": max_single_pct,
            "herfindahl_index": hhi,
            "label": div_label,
        },
        "performance_vs_nifty": perf_series,
        "reconciliation": _reconcile_cash(db, portfolio),
        "fee_model": {
            "brokerage_pct": float(_brokerage_rate() * 100),
            "stt_sell_pct": float(_stt_sell_rate() * 100),
            "cost_basis_method": "Weighted Average Cost (AVG)",
            "cash_flow_treatment": "Buy fees increase cash debit; sell fees reduce net proceeds and realized P&L.",
            "disclaimer": "Paper trading only — no real broker connection or actual orders.",
        },
    }


def get_portfolio_dashboard_summary(db: Session, user_id: Optional[int]) -> Optional[dict[str, Any]]:
    if not user_id:
        return None
    p = db.scalar(select(MarketPortfolio).where(MarketPortfolio.user_id == user_id))
    if not p:
        return None
    view = get_portfolio_view(db, user_id)
    return {
        "total_value": view["summary"]["total_value"],
        "cash_balance": view["summary"]["cash_balance"],
        "unrealized_pnl": view["summary"]["unrealized_pnl"],
        "realized_pnl": view["summary"]["realized_pnl"],
        "total_return_pct": view["summary"]["total_return_pct"],
        "positions_count": view["diversification"]["positions_count"],
        "is_demo": True,
    }


def get_portfolio_history(db: Session, user_id: int, limit: int = 100) -> dict[str, Any]:
    portfolio = get_or_create_portfolio(db, user_id)
    txs = list(
        db.scalars(
            select(MarketTransaction)
            .where(MarketTransaction.portfolio_id == portfolio.id)
            .order_by(desc(MarketTransaction.id))
            .limit(min(500, max(1, limit)))
        ).all()
    )
    return {
        "transactions": [_serialize_tx(t) for t in txs],
        "reconciliation": _reconcile_cash(db, portfolio),
    }


def list_journal_and_analytics(db: Session, user_id: int) -> dict[str, Any]:
    portfolio = get_or_create_portfolio(db, user_id)
    entries = list(
        db.scalars(
            select(MarketInvestmentJournal)
            .where(MarketInvestmentJournal.user_id == user_id)
            .order_by(desc(MarketInvestmentJournal.created_at))
        ).all()
    )
    reason_counts = Counter(e.reason_category for e in entries)
    action_counts = Counter(e.action for e in entries)
    closed = [e for e in entries if e.action == "SELL" and e.outcome_pnl is not None]
    wins = sum(1 for e in closed if e.outcome_pnl > 0)  # type: ignore[operator]
    hold_days = [e.holding_days for e in closed if e.holding_days is not None]
    avg_hold = round(sum(hold_days) / len(hold_days), 1) if hold_days else None

    view = get_portfolio_view(db, user_id)
    top_reason = reason_counts.most_common(1)[0][0] if reason_counts else None
    patterns: list[str] = []
    fomo_cnt = reason_counts.get("fomo", 0) + reason_counts.get("social_media", 0)
    if fomo_cnt > 0:
        patterns.append(f"{fomo_cnt} decision(s) tagged FOMO or social media — verify fundamentals before acting.")
    if view["diversification"]["max_single_position_pct"] > 35:
        patterns.append("High single-stock concentration (>35% of portfolio).")
    if not entries:
        patterns.append("Start tagging trade reasons before orders to build your personal discipline log.")

    return {
        "entries": [
            {
                "id": e.id,
                "transaction_id": e.transaction_id,
                "symbol": e.symbol,
                "action": e.action,
                "reason_category": e.reason_category,
                "confidence_level": e.confidence_level,
                "thesis_note": e.thesis_note,
                "outcome_pnl": dec_to_float(e.outcome_pnl, 2),
                "holding_days": e.holding_days,
                "created_at": iso_utc(e.created_at),
            }
            for e in entries
        ],
        "analytics": {
            "total_entries": len(entries),
            "trade_count": action_counts.get("BUY", 0) + action_counts.get("SELL", 0),
            "reason_frequency": dict(reason_counts),
            "action_frequency": dict(action_counts),
            "top_reason_category": top_reason,
            "closed_trades_count": len(closed),
            "closed_win_rate_pct": round((wins / len(closed)) * 100, 1) if closed else None,
            "avg_holding_days": avg_hold,
            "fomo_or_social_count": fomo_cnt,
            "max_single_position_pct": view["diversification"]["max_single_position_pct"],
            "sectors_count": view["diversification"]["sectors_count"],
            "recurring_patterns": patterns,
        },
        "portfolio_id": portfolio.id,
    }


def add_journal_entry(
    db: Session,
    user_id: int,
    symbol: str,
    action: str,
    reason_category: str,
    confidence_level: Optional[int],
    thesis_note: Optional[str],
) -> dict[str, Any]:
    portfolio = get_or_create_portfolio(db, user_id)
    inst = market_repo.get_instrument_by_symbol(db, symbol)
    if not inst:
        raise MarketAPIError("INSTRUMENT_NOT_FOUND", f"Instrument '{symbol.upper()}' was not found.", status_code=404)
    entry = MarketInvestmentJournal(
        user_id=user_id,
        portfolio_id=portfolio.id,
        symbol=inst.symbol,
        action=action,
        reason_category=reason_category,
        confidence_level=confidence_level,
        thesis_note=thesis_note,
    )
    db.add(entry)
    db.commit()
    db.refresh(entry)
    return {
        "id": entry.id,
        "symbol": entry.symbol,
        "action": entry.action,
        "reason_category": entry.reason_category,
        "confidence_level": entry.confidence_level,
        "thesis_note": entry.thesis_note,
        "created_at": iso_utc(entry.created_at),
    }


def get_anonymized_stats_for_ai(db: Session, user_id: int) -> dict[str, Any]:
    """Minimal anonymized statistics sent to Member 2 POST /explain/portfolio.
    NEVER includes user_id, name, email, or raw thesis_note text.
    """
    data = list_journal_and_analytics(db, user_id)
    a = data["analytics"]
    return {
        "trade_count": a["trade_count"],
        "total_journal_entries": a["total_entries"],
        "reason_frequency": a["reason_frequency"],
        "top_reason_category": a["top_reason_category"],
        "closed_trades_count": a["closed_trades_count"],
        "closed_win_rate_pct": a["closed_win_rate_pct"],
        "avg_holding_days": a["avg_holding_days"],
        "fomo_or_social_count": a["fomo_or_social_count"],
        "max_single_position_pct": a["max_single_position_pct"],
        "sectors_count": a["sectors_count"],
    }
