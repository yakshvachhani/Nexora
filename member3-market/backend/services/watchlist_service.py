"""Multi-list user-owned Watchlist service with threshold alerts."""
from __future__ import annotations

from decimal import Decimal
from typing import Any, Optional

from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from backend.models.market import MarketInstrument, MarketWatchlist, MarketWatchlistItem
from backend.repositories import market_repo
from backend.utils.envelopes import MarketAPIError
from backend.utils.formatting import dec_to_float, iso_utc, q4


def _serialize_item(item: MarketWatchlistItem) -> dict[str, Any]:
    inst = item.instrument
    quote = inst.quote
    last = dec_to_float(quote.last_price, 2) if quote else None
    above = dec_to_float(item.alert_above, 2)
    below = dec_to_float(item.alert_below, 2)
    triggered = None
    if last is not None and above is not None and last >= above:
        triggered = "ABOVE_THRESHOLD"
    elif last is not None and below is not None and last <= below:
        triggered = "BELOW_THRESHOLD"
    return {
        "id": item.id,
        "symbol": inst.symbol,
        "name": inst.name,
        "short_name": inst.short_name or inst.name,
        "exchange": inst.exchange,
        "last_price": last,
        "price_change": dec_to_float(quote.price_change, 2) if quote else None,
        "percent_change": dec_to_float(quote.percent_change, 2) if quote else None,
        "alert_above": above,
        "alert_below": below,
        "alert_status": triggered,
        "notes": item.notes,
        "added_at": iso_utc(item.added_at),
        "is_demo": bool(inst.is_demo),
    }


def _serialize_watchlist(wl: MarketWatchlist, sort_by: str = "added_at", sort_dir: str = "desc") -> dict[str, Any]:
    items = [_serialize_item(it) for it in wl.items]
    reverse = sort_dir.lower() != "asc"
    if sort_by in {"symbol", "name", "last_price", "percent_change", "added_at"}:
        non_null = [i for i in items if i.get(sort_by) is not None]
        nulls = [i for i in items if i.get(sort_by) is None]
        non_null.sort(key=lambda i: i[sort_by], reverse=reverse)
        items = non_null + nulls
    return {
        "id": wl.id,
        "name": wl.name,
        "description": wl.description,
        "is_default": bool(wl.is_default),
        "item_count": len(items),
        "items": items,
        "created_at": iso_utc(wl.created_at),
        "updated_at": iso_utc(wl.updated_at),
    }


def list_watchlists(db: Session, user_id: int, sort_by: str = "added_at", sort_dir: str = "desc") -> list[dict[str, Any]]:
    stmt = (
        select(MarketWatchlist)
        .options(
            joinedload(MarketWatchlist.items)
            .joinedload(MarketWatchlistItem.instrument)
            .joinedload(MarketInstrument.quote)
        )
        .where(MarketWatchlist.user_id == user_id)
        .order_by(MarketWatchlist.is_default.desc(), MarketWatchlist.id.asc())
    )
    wls = list(db.scalars(stmt).unique().all())
    if not wls:
        # Auto-create one empty default watchlist per user
        default_wl = MarketWatchlist(user_id=user_id, name="My Watchlist", description="Default tracked stocks", is_default=True)
        db.add(default_wl)
        db.commit()
        db.refresh(default_wl)
        return [_serialize_watchlist(default_wl)]
    return [_serialize_watchlist(wl, sort_by=sort_by, sort_dir=sort_dir) for wl in wls]


def get_dashboard_watchlist_summary(db: Session, user_id: Optional[int]) -> list[dict[str, Any]]:
    if not user_id:
        return []
    wls = list_watchlists(db, user_id)
    if not wls:
        return []
    flat: list[dict[str, Any]] = []
    seen: set[str] = set()
    for wl in wls:
        for it in wl["items"]:
            if it["symbol"] not in seen:
                seen.add(it["symbol"])
                flat.append({
                    "symbol": it["symbol"],
                    "short_name": it["short_name"],
                    "last_price": it["last_price"],
                    "percent_change": it["percent_change"],
                    "alert_status": it["alert_status"],
                    "watchlist_name": wl["name"],
                })
    return flat[:10]


def _get_owned_watchlist(db: Session, user_id: int, watchlist_id: int) -> MarketWatchlist:
    wl = db.scalar(
        select(MarketWatchlist).where(MarketWatchlist.id == watchlist_id, MarketWatchlist.user_id == user_id)
    )
    if not wl:
        raise MarketAPIError("WATCHLIST_NOT_FOUND", "Watchlist not found.", status_code=404)
    return wl


def create_watchlist(db: Session, user_id: int, name: str, description: Optional[str] = None) -> dict[str, Any]:
    clean_name = name.strip()
    exists = db.scalar(select(MarketWatchlist).where(MarketWatchlist.user_id == user_id, MarketWatchlist.name == clean_name))
    if exists:
        raise MarketAPIError("DUPLICATE_WATCHLIST", f"A watchlist named '{clean_name}' already exists.", status_code=409)
    wl = MarketWatchlist(user_id=user_id, name=clean_name, description=description, is_default=False)
    db.add(wl)
    db.commit()
    db.refresh(wl)
    return _serialize_watchlist(wl)


def rename_watchlist(db: Session, user_id: int, watchlist_id: int, name: Optional[str], description: Optional[str]) -> dict[str, Any]:
    wl = _get_owned_watchlist(db, user_id, watchlist_id)
    if name is not None:
        clean_name = name.strip()
        dup = db.scalar(
            select(MarketWatchlist).where(
                MarketWatchlist.user_id == user_id,
                MarketWatchlist.name == clean_name,
                MarketWatchlist.id != watchlist_id,
            )
        )
        if dup:
            raise MarketAPIError("DUPLICATE_WATCHLIST", f"A watchlist named '{clean_name}' already exists.", status_code=409)
        wl.name = clean_name
    if description is not None:
        wl.description = description
    db.commit()
    db.refresh(wl)
    return _serialize_watchlist(wl)


def delete_watchlist(db: Session, user_id: int, watchlist_id: int) -> dict[str, Any]:
    wl = _get_owned_watchlist(db, user_id, watchlist_id)
    db.delete(wl)
    db.commit()
    return {"deleted_id": watchlist_id}


def add_item(
    db: Session,
    user_id: int,
    watchlist_id: int,
    symbol: str,
    alert_above: Optional[Decimal] = None,
    alert_below: Optional[Decimal] = None,
    notes: Optional[str] = None,
) -> dict[str, Any]:
    wl = _get_owned_watchlist(db, user_id, watchlist_id)
    inst = market_repo.get_instrument_by_symbol(db, symbol)
    if not inst:
        raise MarketAPIError("INSTRUMENT_NOT_FOUND", f"Instrument '{symbol.upper()}' was not found.", status_code=404)
    exists = db.scalar(
        select(MarketWatchlistItem).where(
            MarketWatchlistItem.watchlist_id == wl.id,
            MarketWatchlistItem.instrument_id == inst.id,
        )
    )
    if exists:
        raise MarketAPIError("ALREADY_IN_WATCHLIST", f"{inst.symbol} is already in '{wl.name}'.", status_code=409)
    if alert_above is not None and alert_above <= 0:
        raise MarketAPIError("INVALID_THRESHOLD", "Alert Above must be a positive target price in ₹ (> 0).", status_code=422)
    if alert_below is not None and alert_below <= 0:
        raise MarketAPIError("INVALID_THRESHOLD", "Alert Below must be a positive target price in ₹ (> 0).", status_code=422)
    if alert_above is not None and alert_below is not None and alert_above <= alert_below:
        raise MarketAPIError("INVALID_THRESHOLD", "Alert Above must be greater than Alert Below.", status_code=422)
    item = MarketWatchlistItem(
        watchlist_id=wl.id,
        instrument_id=inst.id,
        alert_above=q4(alert_above) if alert_above is not None else None,
        alert_below=q4(alert_below) if alert_below is not None else None,
        notes=notes,
    )
    db.add(item)
    db.commit()
    db.refresh(item)
    return _serialize_item(item)


def update_item(
    db: Session,
    user_id: int,
    watchlist_id: int,
    symbol: str,
    alert_above: Optional[Decimal] = None,
    alert_below: Optional[Decimal] = None,
    notes: Optional[str] = None,
) -> dict[str, Any]:
    wl = _get_owned_watchlist(db, user_id, watchlist_id)
    inst = market_repo.get_instrument_by_symbol(db, symbol)
    if not inst:
        raise MarketAPIError("INSTRUMENT_NOT_FOUND", f"Instrument '{symbol.upper()}' was not found.", status_code=404)
    item = db.scalar(
        select(MarketWatchlistItem).where(
            MarketWatchlistItem.watchlist_id == wl.id,
            MarketWatchlistItem.instrument_id == inst.id,
        )
    )
    if not item:
        raise MarketAPIError("ITEM_NOT_FOUND", f"{inst.symbol} is not in '{wl.name}'.", status_code=404)
    if alert_above is not None and alert_above <= 0:
        raise MarketAPIError("INVALID_THRESHOLD", "Alert Above must be a positive target price in ₹ (> 0).", status_code=422)
    if alert_below is not None and alert_below <= 0:
        raise MarketAPIError("INVALID_THRESHOLD", "Alert Below must be a positive target price in ₹ (> 0).", status_code=422)
    if alert_above is not None and alert_below is not None and alert_above <= alert_below:
        raise MarketAPIError("INVALID_THRESHOLD", "Alert Above must be greater than Alert Below.", status_code=422)
    item.alert_above = q4(alert_above) if alert_above is not None else None
    item.alert_below = q4(alert_below) if alert_below is not None else None
    if notes is not None:
        item.notes = notes
    db.commit()
    db.refresh(item)
    return _serialize_item(item)


def remove_item(db: Session, user_id: int, watchlist_id: int, symbol: str) -> dict[str, Any]:
    wl = _get_owned_watchlist(db, user_id, watchlist_id)
    inst = market_repo.get_instrument_by_symbol(db, symbol)
    if not inst:
        raise MarketAPIError("INSTRUMENT_NOT_FOUND", f"Instrument '{symbol.upper()}' was not found.", status_code=404)
    item = db.scalar(
        select(MarketWatchlistItem).where(
            MarketWatchlistItem.watchlist_id == wl.id,
            MarketWatchlistItem.instrument_id == inst.id,
        )
    )
    if not item:
        raise MarketAPIError("ITEM_NOT_FOUND", f"{inst.symbol} is not in '{wl.name}'.", status_code=404)
    db.delete(item)
    db.commit()
    return {"removed_symbol": inst.symbol, "watchlist_id": wl.id}
