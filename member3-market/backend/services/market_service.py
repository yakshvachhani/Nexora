"""Core market overview, screening, dashboard, stock research, and chart history service."""
from __future__ import annotations

from datetime import date, timedelta
from decimal import Decimal
from typing import Any, Optional

from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.models.market import (
    MarketCompany,
    MarketCurrentQuote,
    MarketEconomicEvent,
    MarketFundamental,
    MarketInstrument,
    MarketSector,
)
from backend.repositories import market_repo
from backend.services.fixtures import DEMO_SOURCE
from backend.services.indicators import (
    align_and_normalize_series,
    bollinger_bands,
    ema,
    indicator_metadata,
    macd,
    rsi,
    sma,
)
from backend.utils.envelopes import MarketAPIError
from backend.utils.formatting import dec_to_float, get_exchange_session_info, iso_utc, to_ist_str, utc_now


RANGE_TRADING_DAYS: dict[str, Optional[int]] = {
    "1D": 2,
    "5D": 5,
    "1M": 22,
    "3M": 66,
    "6M": 132,
    "1Y": 252,
    "3Y": 756,
    "5Y": 1260,
    "MAX": None,
}


def serialize_quote(inst: MarketInstrument, quote: Optional[MarketCurrentQuote]) -> dict[str, Any]:
    session = get_exchange_session_info(inst.exchange)
    return {
        "symbol": inst.symbol,
        "provider_symbol": inst.provider_symbol,
        "exchange_alt_symbol": inst.exchange_alt_symbol,
        "name": inst.name,
        "short_name": inst.short_name or inst.name,
        "instrument_type": inst.instrument_type,
        "exchange": inst.exchange,
        "region": inst.region,
        "currency": inst.currency,
        "unit": inst.unit,
        "timezone": inst.timezone,
        "sector": inst.sector.code if inst.sector else None,
        "sector_name": inst.sector.name if inst.sector else None,
        "last_price": dec_to_float(quote.last_price, 4 if inst.instrument_type == "currency" else 2) if quote else None,
        "previous_close": dec_to_float(quote.previous_close, 4 if inst.instrument_type == "currency" else 2) if quote else None,
        "open_price": dec_to_float(quote.open_price, 2) if quote else None,
        "day_high": dec_to_float(quote.day_high, 2) if quote else None,
        "day_low": dec_to_float(quote.day_low, 2) if quote else None,
        "week_52_high": dec_to_float(quote.week_52_high, 2) if quote else None,
        "week_52_low": dec_to_float(quote.week_52_low, 2) if quote else None,
        "price_change": dec_to_float(quote.price_change, 4 if inst.instrument_type == "currency" else 2) if quote else None,
        "percent_change": dec_to_float(quote.percent_change, 2) if quote else None,
        "volume": quote.volume if quote else None,
        "avg_volume_20d": quote.avg_volume_20d if quote else None,
        "market_status": session["market_status"],
        "session_info": session,
        "quote_timestamp": iso_utc(quote.quote_timestamp) if quote else None,
        "quote_timestamp_ist": to_ist_str(quote.quote_timestamp) if quote else None,
        "data_delay_note": inst.data_delay_note,
        "adjustment_basis": inst.adjustment_basis,
        "source_name": (quote.source_name if quote else inst.source_name),
        "is_demo": bool(quote.is_demo if quote else inst.is_demo),
        "is_tradable_paper": bool(inst.is_tradable_paper),
    }


def _serialize_equity_row(
    inst: MarketInstrument,
    comp: Optional[MarketCompany],
    quote: Optional[MarketCurrentQuote],
    fund: Optional[MarketFundamental],
    sector: Optional[MarketSector],
) -> dict[str, Any]:
    return {
        "symbol": inst.symbol,
        "exchange_alt_symbol": inst.exchange_alt_symbol,
        "name": inst.name,
        "short_name": inst.short_name or inst.name,
        "exchange": inst.exchange,
        "sector": sector.code if sector else None,
        "sector_name": sector.name if sector else None,
        "industry": comp.industry if comp else None,
        "cap_bracket": comp.cap_bracket if comp else None,
        "market_cap_cr": dec_to_float(comp.market_cap_cr, 2) if comp else None,
        "logo_label": comp.logo_label if comp else inst.symbol[:3],
        "last_price": dec_to_float(quote.last_price, 2) if quote else None,
        "previous_close": dec_to_float(quote.previous_close, 2) if quote else None,
        "price_change": dec_to_float(quote.price_change, 2) if quote else None,
        "percent_change": dec_to_float(quote.percent_change, 2) if quote else None,
        "volume": quote.volume if quote else None,
        "avg_volume_20d": quote.avg_volume_20d if quote else None,
        "week_52_high": dec_to_float(quote.week_52_high, 2) if quote else None,
        "week_52_low": dec_to_float(quote.week_52_low, 2) if quote else None,
        "pe_ratio": dec_to_float(fund.pe_ratio, 2) if fund else None,
        "pb_ratio": dec_to_float(fund.pb_ratio, 2) if fund else None,
        "eps": dec_to_float(fund.eps, 2) if fund else None,
        "roe_pct": dec_to_float(fund.roe_pct, 2) if fund else None,
        "roce_pct": dec_to_float(fund.roce_pct, 2) if fund else None,
        "debt_to_equity": dec_to_float(fund.debt_to_equity, 2) if fund else None,
        "dividend_yield_pct": dec_to_float(fund.dividend_yield_pct, 2) if fund else None,
        "operating_margin_pct": dec_to_float(fund.operating_margin_pct, 2) if fund else None,
        "net_margin_pct": dec_to_float(fund.net_margin_pct, 2) if fund else None,
        "revenue_growth_pct": dec_to_float(fund.revenue_growth_pct, 2) if fund else None,
        "profit_growth_pct": dec_to_float(fund.profit_growth_pct, 2) if fund else None,
        "free_cash_flow_cr": dec_to_float(fund.free_cash_flow_cr, 2) if fund else None,
        "is_demo": bool(quote.is_demo if quote else inst.is_demo),
        "source_name": quote.source_name if quote else inst.source_name,
    }


def _compute_breadth_and_sentiment(equities: list[dict[str, Any]], sectors: list[dict[str, Any]]) -> tuple[dict[str, Any], dict[str, Any]]:
    valid = [e for e in equities if e["percent_change"] is not None]
    excluded = len(equities) - len(valid)
    advances = sum(1 for e in valid if e["percent_change"] > 0)
    declines = sum(1 for e in valid if e["percent_change"] < 0)
    unchanged = sum(1 for e in valid if e["percent_change"] == 0)

    near_52w_high = sum(
        1 for e in valid
        if e["last_price"] is not None and e["week_52_high"] and e["last_price"] >= e["week_52_high"] * 0.95
    )
    near_52w_low = sum(
        1 for e in valid
        if e["last_price"] is not None and e["week_52_low"] and e["last_price"] <= e["week_52_low"] * 1.05
    )
    above_mid = sum(
        1 for e in valid
        if e["last_price"] is not None and e["week_52_high"] is not None and e["week_52_low"] is not None
        and e["last_price"] >= (e["week_52_high"] + e["week_52_low"]) / 2.0
    )

    ad_total = advances + declines
    ad_share = (advances / ad_total) if ad_total > 0 else 0.5
    mid_share = (above_mid / len(valid)) if valid else 0.5
    sec_valid = [s for s in sectors if s["avg_percent_change"] is not None]
    sec_pos_share = (sum(1 for s in sec_valid if s["avg_percent_change"] > 0) / len(sec_valid)) if sec_valid else 0.5

    score = round(50.0 * ad_share + 30.0 * mid_share + 20.0 * sec_pos_share, 1)
    if score < 35:
        label = "Bearish"
    elif score < 45:
        label = "Cautious"
    elif score < 55:
        label = "Neutral"
    elif score < 70:
        label = "Constructive"
    else:
        label = "Bullish"

    breadth = {
        "universe_name": "SmartMoney Tracked Indian Large/Mid-Cap Equities (Demo Fixture)",
        "universe_count": len(equities),
        "included_count": len(valid),
        "excluded_count": excluded,
        "advances": advances,
        "declines": declines,
        "unchanged": unchanged,
        "advance_decline_ratio": round(advances / declines, 2) if declines > 0 else None,
        "near_52w_high_count": near_52w_high,
        "near_52w_low_count": near_52w_low,
    }
    sentiment = {
        "score": score,
        "label": label,
        "scale": "0 (extreme bearish) to 100 (extreme bullish)",
        "formula": "50% * (Advances / (Advances + Declines)) + 30% * (Share above 52W midpoint) + 20% * (Share of positive sectors)",
        "components": {
            "ad_breadth_pct": round(ad_share * 100, 1),
            "above_52w_midpoint_pct": round(mid_share * 100, 1),
            "positive_sectors_pct": round(sec_pos_share * 100, 1),
        },
        "disclaimer": "Rule-based breadth gauge over the tracked demo universe only — not a predictive market signal.",
    }
    return breadth, sentiment


def get_indices_bundle(db: Session) -> dict[str, list[dict[str, Any]]]:
    rows = market_repo.list_instruments_by_types(db, ["index", "global_index", "commodity", "currency"])
    out: dict[str, list[dict[str, Any]]] = {
        "indian_indices": [],
        "global_indices": [],
        "commodities": [],
        "currencies": [],
    }
    for inst in rows:
        item = serialize_quote(inst, inst.quote)
        if inst.instrument_type == "index":
            out["indian_indices"].append(item)
        elif inst.instrument_type == "global_index":
            out["global_indices"].append(item)
        elif inst.instrument_type == "commodity":
            out["commodities"].append(item)
        elif inst.instrument_type == "currency":
            out["currencies"].append(item)
    return out


def get_sectors_summary(db: Session) -> list[dict[str, Any]]:
    eq_rows = market_repo.list_equities_with_fundamentals(db)
    sectors = list(db.scalars(select(MarketSector).order_by(MarketSector.name.asc())).all())
    by_sec: dict[str, list[dict[str, Any]]] = {}
    for inst, comp, quote, fund, sector in eq_rows:
        if sector:
            by_sec.setdefault(sector.code, []).append(_serialize_equity_row(inst, comp, quote, fund, sector))

    results: list[dict[str, Any]] = []
    for sec in sectors:
        stocks = by_sec.get(sec.code, [])
        changes = [s["percent_change"] for s in stocks if s["percent_change"] is not None]
        avg_chg = round(sum(changes) / len(changes), 2) if changes else None
        adv = sum(1 for c in changes if c > 0)
        dec = sum(1 for c in changes if c < 0)
        total_mcap = sum(s["market_cap_cr"] for s in stocks if s["market_cap_cr"] is not None)
        leader = max(stocks, key=lambda s: s["percent_change"] if s["percent_change"] is not None else -999) if stocks else None
        results.append({
            "code": sec.code,
            "name": sec.name,
            "benchmark_symbol": sec.benchmark_symbol,
            "description": sec.description,
            "stock_count": len(stocks),
            "avg_percent_change": avg_chg,
            "advances": adv,
            "declines": dec,
            "total_market_cap_cr": round(total_mcap, 2) if total_mcap else None,
            "top_mover": {
                "symbol": leader["symbol"],
                "short_name": leader["short_name"],
                "percent_change": leader["percent_change"],
            } if leader else None,
            "stocks": [{"symbol": s["symbol"], "short_name": s["short_name"], "percent_change": s["percent_change"], "market_cap_cr": s["market_cap_cr"]} for s in stocks],
        })
    return results


def get_market_overview(db: Session) -> dict[str, Any]:
    bundle = get_indices_bundle(db)
    eq_rows = market_repo.list_equities_with_fundamentals(db)
    equities = [_serialize_equity_row(i, c, q, f, s) for i, c, q, f, s in eq_rows]
    sectors = get_sectors_summary(db)
    breadth, sentiment = _compute_breadth_and_sentiment(equities, sectors)

    valid_chg = [e for e in equities if e["percent_change"] is not None]
    gainers = sorted(valid_chg, key=lambda x: x["percent_change"], reverse=True)[:6]
    losers = sorted(valid_chg, key=lambda x: x["percent_change"])[:6]
    active = sorted(
        [e for e in equities if e["volume"] is not None and e["last_price"] is not None],
        key=lambda x: x["volume"] * x["last_price"],
        reverse=True,
    )[:6]
    volume_leaders = sorted(
        [e for e in equities if e["volume"] is not None],
        key=lambda x: x["volume"],
        reverse=True,
    )[:6]
    highs_52w = sorted(
        [e for e in equities if e["last_price"] and e["week_52_high"]],
        key=lambda x: (x["last_price"] / x["week_52_high"]),
        reverse=True,
    )[:5]
    lows_52w = sorted(
        [e for e in equities if e["last_price"] and e["week_52_low"]],
        key=lambda x: (x["last_price"] / x["week_52_low"]),
    )[:5]

    return {
        "indian_indices": bundle["indian_indices"],
        "global_indices": bundle["global_indices"],
        "commodities": bundle["commodities"],
        "currencies": bundle["currencies"],
        "gainers": gainers,
        "losers": losers,
        "most_active": active,
        "volume_leaders": volume_leaders,
        "near_52w_highs": highs_52w,
        "near_52w_lows": lows_52w,
        "sectors": sectors,
        "breadth": breadth,
        "sentiment": sentiment,
        "heatmap": [
            {
                "symbol": e["symbol"],
                "short_name": e["short_name"],
                "sector": e["sector"],
                "percent_change": e["percent_change"],
                "market_cap_cr": e["market_cap_cr"],
                "last_price": e["last_price"],
            }
            for e in equities
        ],
        "meta_info": {
            "universe_label": f"{len(equities)} tracked NSE equities (Demo Fixture)",
            "is_demo": True,
            "source_name": DEMO_SOURCE,
            "commodity_note": "Gold, Silver, and Brent Crude are international USD futures — NOT Indian retail MCX/jeweller prices.",
            "as_of": iso_utc(utc_now()),
        },
    }


def screen_stocks(
    db: Session,
    q: Optional[str] = None,
    sector: Optional[str] = None,
    industry: Optional[str] = None,
    cap_bracket: Optional[str] = None,
    exchange: Optional[str] = None,
    price_min: Optional[float] = None,
    price_max: Optional[float] = None,
    pe_min: Optional[float] = None,
    pe_max: Optional[float] = None,
    roe_min: Optional[float] = None,
    de_max: Optional[float] = None,
    rev_growth_min: Optional[float] = None,
    profit_growth_min: Optional[float] = None,
    div_yield_min: Optional[float] = None,
    symbols: Optional[str] = None,
    sort_by: str = "market_cap_cr",
    sort_dir: str = "desc",
    page: int = 1,
    page_size: int = 20,
) -> dict[str, Any]:
    rows = market_repo.list_equities_with_fundamentals(db)
    items = [_serialize_equity_row(i, c, q_obj, f, s) for i, c, q_obj, f, s in rows]
    total_universe = len(items)

    if symbols:
        wanted = {s.strip().upper() for s in symbols.split(",") if s.strip()}
        if len(wanted) > 4:
            raise MarketAPIError("TOO_MANY_SYMBOLS", "Compare supports up to 4 companies at a time.", status_code=400)
        items = [x for x in items if x["symbol"] in wanted]

    if q:
        needle = q.strip().lower()
        items = [
            x for x in items
            if needle in x["symbol"].lower()
            or needle in (x["name"] or "").lower()
            or needle in (x["short_name"] or "").lower()
            or needle in (x["exchange_alt_symbol"] or "").lower()
            or needle in (x["industry"] or "").lower()
        ]
    if sector:
        items = [x for x in items if (x["sector"] or "").upper() == sector.upper()]
    if industry:
        ind_l = industry.strip().lower()
        items = [x for x in items if ind_l in (x["industry"] or "").lower()]
    if cap_bracket:
        items = [x for x in items if (x["cap_bracket"] or "").lower() == cap_bracket.lower()]
    if exchange:
        ex_u = exchange.upper()
        items = [x for x in items if ex_u == (x["exchange"] or "").upper() or ex_u in (x["exchange_alt_symbol"] or "").upper()]

    def _flt(key: str, lo: Optional[float] = None, hi: Optional[float] = None) -> None:
        nonlocal items
        if lo is not None:
            items = [x for x in items if x.get(key) is not None and x[key] >= lo]
        if hi is not None:
            items = [x for x in items if x.get(key) is not None and x[key] <= hi]

    _flt("last_price", price_min, price_max)
    _flt("pe_ratio", pe_min, pe_max)
    _flt("roe_pct", roe_min, None)
    _flt("debt_to_equity", None, de_max)
    _flt("revenue_growth_pct", rev_growth_min, None)
    _flt("profit_growth_pct", profit_growth_min, None)
    _flt("dividend_yield_pct", div_yield_min, None)

    allowed_sorts = {
        "symbol", "name", "last_price", "percent_change", "volume", "market_cap_cr",
        "pe_ratio", "pb_ratio", "roe_pct", "roce_pct", "debt_to_equity",
        "revenue_growth_pct", "profit_growth_pct", "dividend_yield_pct",
    }
    sk = sort_by if sort_by in allowed_sorts else "market_cap_cr"
    reverse = sort_dir.lower() != "asc"
    # Keep None values at the end regardless of sort direction
    non_null = [x for x in items if x.get(sk) is not None]
    nulls = [x for x in items if x.get(sk) is None]
    non_null.sort(key=lambda x: x[sk], reverse=reverse)
    sorted_items = non_null + nulls

    total = len(sorted_items)
    page = max(1, page)
    page_size = max(1, min(100, page_size))
    start = (page - 1) * page_size
    paged = sorted_items[start : start + page_size]

    return {
        "items": paged,
        "pagination": {
            "page": page,
            "page_size": page_size,
            "total_items": total,
            "total_pages": max(1, (total + page_size - 1) // page_size),
        },
        "universe_count": total_universe,
        "excluded_by_filters": total_universe - total,
    }


def get_stock_detail(db: Session, symbol: str) -> dict[str, Any]:
    inst = market_repo.get_instrument_by_symbol(db, symbol)
    if not inst:
        raise MarketAPIError("INSTRUMENT_NOT_FOUND", f"Instrument '{symbol.upper()}' was not found.", status_code=404)

    q_data = serialize_quote(inst, inst.quote)
    comp = inst.company
    fund = market_repo.get_fundamental(db, inst.id)
    actions = market_repo.get_corporate_actions(db, inst.id)

    fundamentals = None
    if fund:
        fundamentals = {
            "pe_ratio": dec_to_float(fund.pe_ratio, 2),
            "pb_ratio": dec_to_float(fund.pb_ratio, 2),
            "eps": dec_to_float(fund.eps, 2),
            "roe_pct": dec_to_float(fund.roe_pct, 2),
            "roce_pct": dec_to_float(fund.roce_pct, 2),
            "debt_to_equity": dec_to_float(fund.debt_to_equity, 2),
            "dividend_yield_pct": dec_to_float(fund.dividend_yield_pct, 2),
            "operating_margin_pct": dec_to_float(fund.operating_margin_pct, 2),
            "net_margin_pct": dec_to_float(fund.net_margin_pct, 2),
            "revenue_growth_pct": dec_to_float(fund.revenue_growth_pct, 2),
            "profit_growth_pct": dec_to_float(fund.profit_growth_pct, 2),
            "free_cash_flow_cr": dec_to_float(fund.free_cash_flow_cr, 2),
            "book_value": dec_to_float(fund.book_value, 2),
            "face_value": dec_to_float(fund.face_value, 2),
            "reporting_period": fund.reporting_period,
            "source_name": fund.source_name,
            "is_demo": bool(fund.is_demo),
        }

    company_data = None
    if comp:
        company_data = {
            "industry": comp.industry,
            "cap_bracket": comp.cap_bracket,
            "market_cap_cr": dec_to_float(comp.market_cap_cr, 2),
            "headquarters": comp.headquarters,
            "founded_year": comp.founded_year,
            "logo_label": comp.logo_label,
            "summary": comp.summary,
            "business_model": comp.business_model,
            "products": comp.products or [],
            "customers": comp.customers or [],
            "competitors": comp.competitors or [],
            "ownership": {
                "promoter_pct": dec_to_float(comp.promoter_holding_pct, 2),
                "fii_pct": dec_to_float(comp.fii_holding_pct, 2),
                "dii_pct": dec_to_float(comp.dii_holding_pct, 2),
                "public_pct": dec_to_float(comp.public_holding_pct, 2),
                "as_of": comp.ownership_as_of,
            },
            "disclosures": comp.disclosures or [],
            "source_name": comp.source_name,
            "is_demo": bool(comp.is_demo),
        }

    return {
        "instrument": q_data,
        "company": company_data,
        "fundamentals": fundamentals,
        "corporate_actions": [
            {
                "id": a.id,
                "action_type": a.action_type,
                "ex_date": a.ex_date.isoformat(),
                "record_date": a.record_date.isoformat() if a.record_date else None,
                "title": a.title,
                "details": a.details,
                "value_text": a.value_text,
                "source_name": a.source_name,
                "source_url": a.source_url,
                "is_demo": bool(a.is_demo),
            }
            for a in actions
        ],
    }


def get_stock_fundamentals(db: Session, symbol: str) -> dict[str, Any]:
    detail = get_stock_detail(db, symbol)
    inst = market_repo.get_instrument_by_symbol(db, symbol)
    assert inst is not None
    stmts = market_repo.get_financial_statements(db, inst.id)

    organized: dict[str, dict[str, list[dict[str, Any]]]] = {
        "annual": {"pnl": [], "balance_sheet": [], "cash_flow": []},
        "quarterly": {"pnl": [], "balance_sheet": [], "cash_flow": []},
    }
    for st in stmts:
        organized.setdefault(st.period_type, {}).setdefault(st.statement_type, []).append({
            "period_label": st.period_label,
            "period_end_date": st.period_end_date.isoformat() if st.period_end_date else None,
            "currency": st.currency,
            "unit_scale": st.unit_scale,
            "line_items": st.line_items,
            "source_name": st.source_name,
            "is_demo": bool(st.is_demo),
        })

    return {
        "symbol": inst.symbol,
        "name": inst.name,
        "metrics": detail["fundamentals"],
        "statements": organized,
        "ownership": detail["company"]["ownership"] if detail["company"] else None,
        "corporate_actions": detail["corporate_actions"],
    }


def get_stock_history(
    db: Session,
    symbol: str,
    range_key: str = "6M",
    indicators_param: Optional[str] = None,
    compare: Optional[str] = None,
    as_of: Optional[date] = None,
) -> dict[str, Any]:
    inst = market_repo.get_instrument_by_symbol(db, symbol)
    if not inst:
        raise MarketAPIError("INSTRUMENT_NOT_FOUND", f"Instrument '{symbol.upper()}' was not found.", status_code=404)

    rk = range_key.upper().strip()
    if rk not in RANGE_TRADING_DAYS:
        raise MarketAPIError("INVALID_RANGE", f"Unsupported range '{range_key}'. Use one of: {', '.join(RANGE_TRADING_DAYS.keys())}.", status_code=400)

    # Always pull full history up to `as_of` so indicators have warm-up data before slicing
    full_rows = market_repo.get_history(db, inst.id, end_date=as_of)
    if not full_rows:
        return {
            "symbol": inst.symbol,
            "range": rk,
            "available_ranges": [],
            "bars": [],
            "indicators": {},
            "indicator_meta": indicator_metadata(),
            "comparison": None,
            "warning": "No historical price observations available for this instrument.",
        }

    total_bars = len(full_rows)
    available_ranges = [
        k for k, min_bars in [
            ("1D", 2), ("5D", 5), ("1M", 22), ("3M", 66), ("6M", 132), ("1Y", 252), ("MAX", 1)
        ] if total_bars >= min_bars
    ]
    if total_bars >= 756:
        available_ranges.append("3Y")
    if total_bars >= 1260:
        available_ranges.append("5Y")

    closes_all = [dec_to_float(r.close_price, 4) for r in full_rows]
    req_inds = {s.strip().lower() for s in (indicators_param or "").split(",") if s.strip()}

    computed_inds: dict[str, Any] = {}
    if "sma" in req_inds or "sma20" in req_inds:
        computed_inds["sma_20"] = sma(closes_all, 20)
    if "sma" in req_inds or "sma50" in req_inds:
        computed_inds["sma_50"] = sma(closes_all, 50)
    if "sma" in req_inds or "sma200" in req_inds:
        computed_inds["sma_200"] = sma(closes_all, 200)
    if "ema" in req_inds or "ema20" in req_inds:
        computed_inds["ema_20"] = ema(closes_all, 20)
    if "rsi" in req_inds:
        computed_inds["rsi_14"] = rsi(closes_all, 14)
    if "macd" in req_inds:
        computed_inds["macd"] = macd(closes_all, 12, 26, 9)
    if "bb" in req_inds or "bollinger" in req_inds:
        computed_inds["bollinger"] = bollinger_bands(closes_all, 20, 2.0)

    count = RANGE_TRADING_DAYS[rk]
    slice_start = max(0, total_bars - count) if count is not None else 0
    sliced_rows = full_rows[slice_start:]

    warning = None
    if count is not None and total_bars < count:
        warning = f"Requested range {rk} exceeds stored history ({total_bars} sessions); returning all available sessions."

    bars = [
        {
            "date": r.trade_date.isoformat(),
            "open": dec_to_float(r.open_price, 4),
            "high": dec_to_float(r.high_price, 4),
            "low": dec_to_float(r.low_price, 4),
            "close": dec_to_float(r.close_price, 4),
            "adj_close": dec_to_float(r.adj_close_price, 4),
            "volume": r.volume,
        }
        for r in sliced_rows
    ]

    sliced_inds: dict[str, Any] = {}
    for k, v in computed_inds.items():
        if isinstance(v, dict):
            sliced_inds[k] = {subk: subv[slice_start:] for subk, subv in v.items()}
        else:
            sliced_inds[k] = v[slice_start:]

    comparison = None
    if compare:
        comp_syms = [inst.symbol] + [s.strip().upper() for s in compare.split(",") if s.strip() and s.strip().upper() != inst.symbol][:3]
        series_map: dict[str, list[dict[str, Any]]] = {
            inst.symbol: [{"date": b["date"], "close": b["close"]} for b in bars]
        }
        start_dt = sliced_rows[0].trade_date
        end_dt = sliced_rows[-1].trade_date
        for cs in comp_syms[1:]:
            c_inst = market_repo.get_instrument_by_symbol(db, cs)
            if not c_inst:
                continue
            c_rows = market_repo.get_history(db, c_inst.id, start_date=start_dt, end_date=end_dt)
            series_map[c_inst.symbol] = [{"date": r.trade_date.isoformat(), "close": dec_to_float(r.close_price, 4)} for r in c_rows]
        if len(series_map) >= 2:
            comparison = align_and_normalize_series(series_map, base_value=100.0)

    return {
        "symbol": inst.symbol,
        "name": inst.name,
        "currency": inst.currency,
        "unit": inst.unit,
        "adjustment_basis": inst.adjustment_basis,
        "range": rk,
        "available_ranges": available_ranges,
        "total_stored_sessions": total_bars,
        "bars": bars,
        "indicators": sliced_inds,
        "indicator_meta": indicator_metadata(),
        "comparison": comparison,
        "warning": warning,
        "is_demo": bool(inst.is_demo),
        "source_name": inst.source_name,
    }


def get_dashboard_summary(
    db: Session,
    watchlist_summary: list[dict[str, Any]],
    portfolio_summary: Optional[dict[str, Any]],
) -> dict[str, Any]:
    """Contract-compliant /api/v1/market/dashboard payload."""
    overview = get_market_overview(db)
    upcoming_events = list(
        db.scalars(
            select(MarketEconomicEvent)
            .where(MarketEconomicEvent.event_date >= date(2026, 12, 1))
            .order_by(MarketEconomicEvent.event_date.asc())
            .limit(6)
        ).all()
    )
    events_list = [
        {
            "id": ev.id,
            "event_key": ev.event_key,
            "title": ev.title,
            "category": ev.category,
            "country": ev.country,
            "importance": ev.importance,
            "event_date": ev.event_date.isoformat(),
            "is_date_verified": bool(ev.is_date_verified),
            "related_topic": ev.related_topic,
            "related_article_id": ev.related_article_id,
            "is_demo": bool(ev.is_demo),
        }
        for ev in upcoming_events
    ]
    return {
        "indices": overview["indian_indices"][:4],
        "commodities": overview["commodities"],
        "currencies": overview["currencies"],
        "gainers": overview["gainers"][:5],
        "losers": overview["losers"][:5],
        "sentiment": overview["sentiment"],
        "watchlist": watchlist_summary,
        "events": events_list,
        "portfolio": portfolio_summary,
    }
