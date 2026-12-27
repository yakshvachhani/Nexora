"""User-owned Watchlist routes."""
from __future__ import annotations

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from backend.database import get_db
from backend.schemas.market import (
    WatchlistCreateRequest,
    WatchlistItemCreateRequest,
    WatchlistItemUpdateRequest,
    WatchlistRenameRequest,
)
from backend.services import watchlist_service
from backend.services.auth import AuthenticatedUser, get_current_user
from backend.utils.envelopes import ok

router = APIRouter(prefix="/watchlist", tags=["Watchlists"])


@router.get("")
async def get_watchlists(
    sort_by: str = Query(default="added_at"),
    sort_dir: str = Query(default="desc"),
    db: Session = Depends(get_db),
    user: AuthenticatedUser = Depends(get_current_user),
):
    data = watchlist_service.list_watchlists(db, user.id, sort_by=sort_by, sort_dir=sort_dir)
    return ok(data, "Watchlists loaded")


@router.post("", status_code=201)
async def create_watchlist(
    body: WatchlistCreateRequest,
    db: Session = Depends(get_db),
    user: AuthenticatedUser = Depends(get_current_user),
):
    data = watchlist_service.create_watchlist(db, user.id, body.name, body.description)
    return ok(data, "Watchlist created", status_code=201)


@router.patch("/{watchlist_id}")
async def rename_watchlist(
    watchlist_id: int,
    body: WatchlistRenameRequest,
    db: Session = Depends(get_db),
    user: AuthenticatedUser = Depends(get_current_user),
):
    data = watchlist_service.rename_watchlist(db, user.id, watchlist_id, body.name, body.description)
    return ok(data, "Watchlist updated")


@router.delete("/{watchlist_id}")
async def delete_watchlist(
    watchlist_id: int,
    db: Session = Depends(get_db),
    user: AuthenticatedUser = Depends(get_current_user),
):
    data = watchlist_service.delete_watchlist(db, user.id, watchlist_id)
    return ok(data, "Watchlist deleted")


@router.post("/{watchlist_id}/items", status_code=201)
async def add_watchlist_item(
    watchlist_id: int,
    body: WatchlistItemCreateRequest,
    db: Session = Depends(get_db),
    user: AuthenticatedUser = Depends(get_current_user),
):
    data = watchlist_service.add_item(
        db, user.id, watchlist_id, body.symbol,
        alert_above=body.alert_above, alert_below=body.alert_below, notes=body.notes,
    )
    return ok(data, "Instrument added to watchlist", status_code=201)


@router.patch("/{watchlist_id}/items/{symbol}")
async def update_watchlist_item(
    watchlist_id: int,
    symbol: str,
    body: WatchlistItemUpdateRequest,
    db: Session = Depends(get_db),
    user: AuthenticatedUser = Depends(get_current_user),
):
    data = watchlist_service.update_item(
        db, user.id, watchlist_id, symbol,
        alert_above=body.alert_above, alert_below=body.alert_below, notes=body.notes,
    )
    return ok(data, "Watchlist item alert updated")


@router.delete("/{watchlist_id}/items/{symbol}")
async def remove_watchlist_item(
    watchlist_id: int,
    symbol: str,
    db: Session = Depends(get_db),
    user: AuthenticatedUser = Depends(get_current_user),
):
    data = watchlist_service.remove_item(db, user.id, watchlist_id, symbol)
    return ok(data, "Instrument removed from watchlist")
