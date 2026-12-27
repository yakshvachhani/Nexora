"""Public/authenticated market overview, indices, screening, and stock research routes."""
from __future__ import annotations

from datetime import date
from typing import Optional

from fastapi import APIRouter, Depends, Header, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.config import get_settings
from backend.database import get_db
from backend.models.market import MarketSavedScreener
from backend.repositories import market_repo
from backend.schemas.market import ExplainRequest, ScreenerCreateRequest
from backend.services import market_service, peer_clients, portfolio_service, watchlist_service
from backend.services.auth import AuthenticatedUser, get_current_user, get_optional_user
from backend.services.fixtures import DEMO_SOURCE
from backend.utils.envelopes import MarketAPIError, ok
from backend.utils.formatting import iso_utc, utc_now

router = APIRouter(tags=["Market Data & Research"])


def _demo_meta(extra: Optional[dict] = None) -> dict:
    meta = {
        "as_of": iso_utc(utc_now()),
        "source": DEMO_SOURCE if get_settings().market_data_provider == "offline" else get_settings().market_data_provider,
        "is_demo": get_settings().market_data_provider == "offline",
    }
    if extra:
        meta.update(extra)
    return meta


@router.get("/dashboard")
async def market_dashboard(
    db: Session = Depends(get_db),
    user: Optional[AuthenticatedUser] = Depends(get_optional_user),
):
    wl_summary = watchlist_service.get_dashboard_watchlist_summary(db, user.id if user else None)
    pf_summary = portfolio_service.get_portfolio_dashboard_summary(db, user.id if user else None)
    data = market_service.get_dashboard_summary(db, wl_summary, pf_summary)
    return ok(data, "Market dashboard loaded", _demo_meta())


@router.get("/overview")
async def market_overview(db: Session = Depends(get_db)):
    data = market_service.get_market_overview(db)
    return ok(data, "Market overview loaded", _demo_meta())


@router.get("/indices")
async def market_indices(db: Session = Depends(get_db)):
    data = market_service.get_indices_bundle(db)
    return ok(
        data,
        "Indices, commodities, and currencies loaded",
        _demo_meta({"commodity_disclaimer": "International USD benchmark futures — not Indian retail prices."}),
    )


@router.get("/gainers")
async def market_gainers(
    limit: int = Query(default=10, ge=1, le=50),
    db: Session = Depends(get_db),
):
    ov = market_service.get_market_overview(db)
    res = market_service.screen_stocks(db, sort_by="percent_change", sort_dir="desc", page=1, page_size=limit)
    gainers = [x for x in res["items"] if x["percent_change"] is not None and x["percent_change"] >= 0]
    return ok(
        gainers,
        "Top gainers loaded",
        _demo_meta({"universe_count": res["universe_count"], "breadth": ov["breadth"]}),
    )


@router.get("/losers")
async def market_losers(
    limit: int = Query(default=10, ge=1, le=50),
    db: Session = Depends(get_db),
):
    ov = market_service.get_market_overview(db)
    res = market_service.screen_stocks(db, sort_by="percent_change", sort_dir="asc", page=1, page_size=limit)
    losers = [x for x in res["items"] if x["percent_change"] is not None and x["percent_change"] <= 0]
    return ok(
        losers,
        "Top losers loaded",
        _demo_meta({"universe_count": res["universe_count"], "breadth": ov["breadth"]}),
    )


@router.get("/sectors")
async def market_sectors(db: Session = Depends(get_db)):
    data = market_service.get_sectors_summary(db)
    return ok(data, "Sector performance loaded", _demo_meta())


@router.get("/stocks")
async def list_stocks(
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
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=26, ge=1, le=100),
    db: Session = Depends(get_db),
):
    data = market_service.screen_stocks(
        db=db, q=q, sector=sector, industry=industry, cap_bracket=cap_bracket,
        exchange=exchange, price_min=price_min, price_max=price_max,
        pe_min=pe_min, pe_max=pe_max, roe_min=roe_min, de_max=de_max,
        rev_growth_min=rev_growth_min, profit_growth_min=profit_growth_min,
        div_yield_min=div_yield_min, symbols=symbols,
        sort_by=sort_by, sort_dir=sort_dir, page=page, page_size=page_size,
    )
    return ok(data, "Stocks loaded", _demo_meta())


@router.get("/stocks/{symbol}")
async def stock_detail(
    symbol: str,
    include_news: bool = True,
    authorization: Optional[str] = Header(default=None),
    db: Session = Depends(get_db),
):
    data = market_service.get_stock_detail(db, symbol)
    if include_news:
        data["news"] = await peer_clients.fetch_company_news(symbol.upper(), auth_header=authorization)
    return ok(data, "Stock research loaded", _demo_meta({"is_demo": data["instrument"]["is_demo"]}))


@router.get("/stocks/{symbol}/history")
async def stock_history(
    symbol: str,
    range: str = Query(default="6M", alias="range"),
    indicators: Optional[str] = Query(default=None, description="Comma-separated: sma,ema,rsi,macd,bb"),
    compare: Optional[str] = Query(default=None, description="Comma-separated symbols to normalize against"),
    as_of: Optional[date] = Query(default=None, description="Optional cut-off date for replay (no future bars)"),
    db: Session = Depends(get_db),
):
    data = market_service.get_stock_history(db, symbol, range_key=range, indicators_param=indicators, compare=compare, as_of=as_of)
    return ok(data, "Historical series loaded", _demo_meta({"is_demo": data.get("is_demo", True)}))


@router.get("/stocks/{symbol}/fundamentals")
async def stock_fundamentals(symbol: str, db: Session = Depends(get_db)):
    data = market_service.get_stock_fundamentals(db, symbol)
    return ok(data, "Fundamentals and financial statements loaded", _demo_meta())


@router.get("/stocks/{symbol}/news")
async def stock_news(
    symbol: str,
    authorization: Optional[str] = Header(default=None),
    db: Session = Depends(get_db),
):
    inst = market_repo.get_instrument_by_symbol(db, symbol)
    if not inst:
        raise MarketAPIError("INSTRUMENT_NOT_FOUND", f"Instrument '{symbol.upper()}' was not found.", status_code=404)
    data = await peer_clients.fetch_company_news(inst.symbol, auth_header=authorization)
    return ok(data, "Company news loaded", _demo_meta({"is_demo": data.get("is_demo", True)}))


@router.post("/stocks/{symbol}/explain")
async def explain_stock(
    symbol: str,
    body: ExplainRequest,
    authorization: Optional[str] = Header(default=None),
    db: Session = Depends(get_db),
):
    detail = market_service.get_stock_detail(db, symbol)
    fund = detail.get("fundamentals") or {}
    comp = detail.get("company") or {}
    evidence = {
        "symbol": detail["instrument"]["symbol"],
        "name": detail["instrument"]["name"],
        "sector": detail["instrument"]["sector_name"],
        "industry": comp.get("industry"),
        "market_cap_cr": comp.get("market_cap_cr"),
        "last_price": detail["instrument"]["last_price"],
        "pe_ratio": fund.get("pe_ratio"),
        "pb_ratio": fund.get("pb_ratio"),
        "roe_pct": fund.get("roe_pct"),
        "debt_to_equity": fund.get("debt_to_equity"),
        "operating_margin_pct": fund.get("operating_margin_pct"),
        "net_margin_pct": fund.get("net_margin_pct"),
        "revenue_growth_pct": fund.get("revenue_growth_pct"),
        "profit_growth_pct": fund.get("profit_growth_pct"),
        "free_cash_flow_cr": fund.get("free_cash_flow_cr"),
        "reporting_period": fund.get("reporting_period"),
        "is_demo": detail["instrument"]["is_demo"],
    }
    explanation = await peer_clients.request_ai_explanation("company", body.language, evidence, auth_header=authorization)
    return ok(explanation, "Company explanation ready", _demo_meta({"provider_status": explanation.get("provider_status")}))


# --- Saved Screeners (user-owned) ---

@router.get("/screeners")
async def list_screeners(
    db: Session = Depends(get_db),
    user: AuthenticatedUser = Depends(get_current_user),
):
    rows = list(
        db.scalars(
            select(MarketSavedScreener)
            .where(MarketSavedScreener.user_id == user.id)
            .order_by(MarketSavedScreener.created_at.desc())
        ).all()
    )
    data = [
        {
            "id": r.id,
            "name": r.name,
            "filters": r.filters_json,
            "sort_by": r.sort_by,
            "sort_dir": r.sort_dir,
            "created_at": iso_utc(r.created_at),
        }
        for r in rows
    ]
    return ok(data, "Saved screeners loaded")


@router.post("/screeners", status_code=201)
async def create_screener(
    body: ScreenerCreateRequest,
    db: Session = Depends(get_db),
    user: AuthenticatedUser = Depends(get_current_user),
):
    clean = body.name.strip()
    dup = db.scalar(
        select(MarketSavedScreener).where(MarketSavedScreener.user_id == user.id, MarketSavedScreener.name == clean)
    )
    if dup:
        raise MarketAPIError("DUPLICATE_SCREENER", f"Screener '{clean}' already exists.", status_code=409)
    row = MarketSavedScreener(
        user_id=user.id,
        name=clean,
        filters_json=body.filters,
        sort_by=body.sort_by,
        sort_dir=body.sort_dir,
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    return ok({"id": row.id, "name": row.name, "filters": row.filters_json, "sort_by": row.sort_by, "sort_dir": row.sort_dir}, "Screener saved", status_code=201)


@router.delete("/screeners/{screener_id}")
async def delete_screener(
    screener_id: int,
    db: Session = Depends(get_db),
    user: AuthenticatedUser = Depends(get_current_user),
):
    row = db.scalar(
        select(MarketSavedScreener).where(MarketSavedScreener.id == screener_id, MarketSavedScreener.user_id == user.id)
    )
    if not row:
        raise MarketAPIError("SCREENER_NOT_FOUND", "Saved screener not found.", status_code=404)
    db.delete(row)
    db.commit()
    return ok({"deleted_id": screener_id}, "Screener deleted")
