"""Idempotent database seeder for SmartMoney Member 3 demo fixtures."""
from __future__ import annotations

from decimal import Decimal
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from backend.models.market import (
    MarketCompany,
    MarketCorporateAction,
    MarketCurrentQuote,
    MarketEconomicEvent,
    MarketFinancialStatement,
    MarketFundamental,
    MarketHistoricalPrice,
    MarketInstrument,
    MarketSector,
)
from backend.services.fixtures import (
    COMPANIES,
    DEMO_QUOTE_TIMESTAMP,
    DEMO_SOURCE,
    ECONOMIC_EVENTS,
    INDICES_AND_MACRO,
    SECTORS,
    build_corporate_actions,
    build_financial_statements,
    generate_ohlcv_series,
    generate_trading_dates,
    get_shock_map_for_symbol,
)
from backend.utils.formatting import d, q2, q4


def _compute_quote_from_series(rows: list[dict], source_name: str, note: str) -> dict:
    last = rows[-1]
    prev = rows[-2] if len(rows) >= 2 else last
    last_close = q4(last["close_price"])
    prev_close = q4(prev["close_price"])
    change = q4(last_close - prev_close)
    pct = q4((change / prev_close) * Decimal("100")) if prev_close > 0 else Decimal("0")
    window_252 = rows[-252:]
    w52_high = max(q4(r["high_price"]) for r in window_252 if r["high_price"] is not None)
    w52_low = min(q4(r["low_price"]) for r in window_252 if r["low_price"] is not None)
    vols_20 = [r["volume"] for r in rows[-20:] if r["volume"] is not None]
    avg_vol_20 = int(round(sum(vols_20) / len(vols_20))) if vols_20 else None
    return {
        "last_price": last_close,
        "previous_close": prev_close,
        "open_price": q4(last["open_price"]),
        "day_high": q4(last["high_price"]),
        "day_low": q4(last["low_price"]),
        "week_52_high": w52_high,
        "week_52_low": w52_low,
        "price_change": change,
        "percent_change": pct,
        "volume": last["volume"],
        "avg_volume_20d": avg_vol_20,
        "market_status": "CLOSED",
        "quote_timestamp": DEMO_QUOTE_TIMESTAMP,
        "freshness_seconds": 0,
        "source_name": source_name,
        "data_note": note,
        "is_demo": True,
    }


def seed_market_database(db: Session, force: bool = False) -> dict[str, int]:
    """Seed all market_* reference/fixture tables idempotently."""
    existing_inst = db.scalar(select(func.count(MarketInstrument.id))) or 0
    if existing_inst >= len(INDICES_AND_MACRO) + len(COMPANIES) and not force:
        return {"skipped": 1, "instruments": int(existing_inst)}

    trading_dates = generate_trading_dates(count=310)
    stats = {"sectors": 0, "instruments": 0, "companies": 0, "history_rows": 0, "events": 0}

    # 1. Sectors
    sector_map: dict[str, MarketSector] = {}
    for s in SECTORS:
        obj = db.scalar(select(MarketSector).where(MarketSector.code == s["code"]))
        if not obj:
            obj = MarketSector(**s)
            db.add(obj)
            db.flush()
            stats["sectors"] += 1
        sector_map[s["code"]] = obj

    # 2. Indices, global benchmarks, commodities, FX
    for item in INDICES_AND_MACRO:
        inst = db.scalar(select(MarketInstrument).where(MarketInstrument.symbol == item["symbol"]))
        if not inst:
            sector_id = sector_map[item["sector_code"]].id if item.get("sector_code") in sector_map else None
            inst = MarketInstrument(
                symbol=item["symbol"],
                provider_symbol=item["provider_symbol"],
                name=item["name"],
                short_name=item["short_name"],
                instrument_type=item["instrument_type"],
                exchange=item["exchange"],
                currency=item["currency"],
                unit=item["unit"],
                timezone=item["timezone"],
                sector_id=sector_id,
                region=item["region"],
                is_benchmark=item["is_benchmark"],
                is_tradable_paper=False,
                adjustment_basis="index_level" if "index" in item["instrument_type"] else "spot_or_front_futures",
                data_delay_note=item["delay"],
                source_name=DEMO_SOURCE,
                is_demo=True,
                is_active=True,
            )
            db.add(inst)
            db.flush()
            stats["instruments"] += 1

        hist_count = db.scalar(select(func.count(MarketHistoricalPrice.id)).where(MarketHistoricalPrice.instrument_id == inst.id)) or 0
        if hist_count == 0:
            series = generate_ohlcv_series(
                symbol=item["symbol"],
                dates=trading_dates,
                end_target_price=item["base_price"],
                volatility=item["vol"],
                drift=item["drift"],
                avg_volume=item["avg_vol"],
                shock_map=get_shock_map_for_symbol(item["symbol"]),
            )
            db.add_all([
                MarketHistoricalPrice(
                    instrument_id=inst.id,
                    trade_date=r["trade_date"],
                    open_price=q4(r["open_price"]),
                    high_price=q4(r["high_price"]),
                    low_price=q4(r["low_price"]),
                    close_price=q4(r["close_price"]),
                    adj_close_price=q4(r["adj_close_price"]),
                    volume=r["volume"],
                    source_name=DEMO_SOURCE,
                    is_demo=True,
                )
                for r in series
            ])
            stats["history_rows"] += len(series)
            quote_vals = _compute_quote_from_series(series, DEMO_SOURCE, item["delay"])
            existing_q = db.scalar(select(MarketCurrentQuote).where(MarketCurrentQuote.instrument_id == inst.id))
            if not existing_q:
                db.add(MarketCurrentQuote(instrument_id=inst.id, **quote_vals))

    # 3. 26 Indian Companies
    for c in COMPANIES:
        inst = db.scalar(select(MarketInstrument).where(MarketInstrument.symbol == c["symbol"]))
        if not inst:
            sector_id = sector_map[c["sector"]].id
            inst = MarketInstrument(
                symbol=c["symbol"],
                provider_symbol=c["symbol"],
                name=c["name"],
                short_name=c["short_name"],
                instrument_type="equity",
                exchange="NSE",
                exchange_alt_symbol=f"BSE:{c['bse']}",
                currency="INR",
                unit="share",
                timezone="Asia/Kolkata",
                sector_id=sector_id,
                region="IN",
                is_benchmark=False,
                is_tradable_paper=True,
                adjustment_basis="split_and_bonus_adjusted_demo",
                data_delay_note="Demo fixture (simulated close — not live)",
                source_name=DEMO_SOURCE,
                is_demo=True,
                is_active=True,
            )
            db.add(inst)
            db.flush()
            stats["instruments"] += 1

        comp = db.scalar(select(MarketCompany).where(MarketCompany.instrument_id == inst.id))
        if not comp:
            db.add(
                MarketCompany(
                    instrument_id=inst.id,
                    industry=c["industry"],
                    cap_bracket=c["cap"],
                    market_cap_cr=q2(c["mcap_cr"]),
                    headquarters=c["hq"],
                    founded_year=c["founded"],
                    website=None,
                    logo_label=c["symbol"].split(".")[0][:3],
                    summary=c["bm"],
                    business_model=c["bm"],
                    products=c["products"],
                    customers=c["customers"],
                    competitors=c["competitors"],
                    promoter_holding_pct=d(c["prom"]),
                    fii_holding_pct=d(c["fii"]),
                    dii_holding_pct=d(c["dii"]),
                    public_holding_pct=d(c["pub"]),
                    ownership_as_of="Q2 FY27 (Demo Fixture)",
                    disclosures=[
                        {"date": "2026-10-16", "title": "Quarterly Financial Results Filing (Demo)", "type": "Financial Results"},
                        {"date": "2026-09-05", "title": "Annual General Meeting Summary (Demo)", "type": "Governance"},
                    ],
                    source_name=DEMO_SOURCE,
                    is_demo=True,
                )
            )
            stats["companies"] += 1

        fund = db.scalar(select(MarketFundamental).where(MarketFundamental.instrument_id == inst.id))
        if not fund:
            db.add(
                MarketFundamental(
                    instrument_id=inst.id,
                    pe_ratio=d(c["pe"]),
                    pb_ratio=d(c["pb"]),
                    eps=d(c["eps"]),
                    roe_pct=d(c["roe"]),
                    roce_pct=d(c["roce"]),
                    debt_to_equity=d(c["de"]),
                    dividend_yield_pct=d(c["dy"]),
                    operating_margin_pct=d(c["opm"]),
                    net_margin_pct=d(c["npm"]),
                    revenue_growth_pct=d(c["rev_g"]),
                    profit_growth_pct=d(c["prof_g"]),
                    free_cash_flow_cr=d(c["fcf_cr"]),
                    book_value=d(c["bv"]),
                    face_value=d(c["fv"]),
                    reporting_period="TTM FY26 (Demo)",
                    source_name=DEMO_SOURCE,
                    is_demo=True,
                )
            )

        stmt_cnt = db.scalar(select(func.count(MarketFinancialStatement.id)).where(MarketFinancialStatement.instrument_id == inst.id)) or 0
        if stmt_cnt == 0:
            for st in build_financial_statements(c):
                db.add(
                    MarketFinancialStatement(
                        instrument_id=inst.id,
                        statement_type=st["statement_type"],
                        period_type=st["period_type"],
                        period_label=st["period_label"],
                        period_end_date=st["period_end_date"],
                        currency="INR",
                        unit_scale="INR Crore",
                        line_items=st["line_items"],
                        source_name=DEMO_SOURCE,
                        is_demo=True,
                    )
                )

        act_cnt = db.scalar(select(func.count(MarketCorporateAction.id)).where(MarketCorporateAction.instrument_id == inst.id)) or 0
        if act_cnt == 0:
            for act in build_corporate_actions(c["symbol"]):
                db.add(
                    MarketCorporateAction(
                        instrument_id=inst.id,
                        action_type=act["action_type"],
                        ex_date=act["ex_date"],
                        record_date=act["record_date"],
                        title=act["title"],
                        details=act["details"],
                        value_text=act["value_text"],
                        source_name=DEMO_SOURCE,
                        is_demo=True,
                    )
                )

        hist_count = db.scalar(select(func.count(MarketHistoricalPrice.id)).where(MarketHistoricalPrice.instrument_id == inst.id)) or 0
        if hist_count == 0:
            series = generate_ohlcv_series(
                symbol=c["symbol"],
                dates=trading_dates,
                end_target_price=c["base"],
                volatility=c["vol"],
                drift=c["drift"],
                avg_volume=c["avg_vol"],
                shock_map=get_shock_map_for_symbol(c["symbol"]),
            )
            db.add_all([
                MarketHistoricalPrice(
                    instrument_id=inst.id,
                    trade_date=r["trade_date"],
                    open_price=q4(r["open_price"]),
                    high_price=q4(r["high_price"]),
                    low_price=q4(r["low_price"]),
                    close_price=q4(r["close_price"]),
                    adj_close_price=q4(r["adj_close_price"]),
                    volume=r["volume"],
                    source_name=DEMO_SOURCE,
                    is_demo=True,
                )
                for r in series
            ])
            stats["history_rows"] += len(series)
            quote_vals = _compute_quote_from_series(series, DEMO_SOURCE, "Simulated closing quote — not live")
            existing_q = db.scalar(select(MarketCurrentQuote).where(MarketCurrentQuote.instrument_id == inst.id))
            if not existing_q:
                db.add(MarketCurrentQuote(instrument_id=inst.id, **quote_vals))

    # 4. Economic Events
    for ev in ECONOMIC_EVENTS:
        exists = db.scalar(select(MarketEconomicEvent).where(MarketEconomicEvent.event_key == ev["event_key"]))
        if not exists:
            db.add(MarketEconomicEvent(**ev))
            stats["events"] += 1

    db.commit()
    return stats
