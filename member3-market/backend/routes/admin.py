"""Staff-only administrative routes for Member 1's Admin UI."""
from __future__ import annotations

from datetime import datetime

from fastapi import APIRouter, Depends
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from backend.config import get_settings
from backend.database import get_db
from backend.models.market import (
    MarketCurrentQuote,
    MarketEconomicEvent,
    MarketHistoricalPrice,
    MarketInstrument,
    MarketMovementAnalysis,
    MarketPortfolio,
    MarketTransaction,
    MarketWatchlist,
)
from backend.schemas.market import AdminEventCreateRequest, AdminEventUpdateRequest
from backend.services.auth import AuthenticatedUser, require_staff_user
from backend.services.calendar_service import serialize_event
from backend.services.market_provider import get_provider
from backend.utils.envelopes import MarketAPIError, ok
from backend.utils.formatting import iso_utc, utc_now

router = APIRouter(prefix="/admin", tags=["Staff Admin"])


@router.post("/events", status_code=201)
async def admin_create_event(
    body: AdminEventCreateRequest,
    db: Session = Depends(get_db),
    staff: AuthenticatedUser = Depends(require_staff_user),
):
    exists = db.scalar(select(MarketEconomicEvent).where(MarketEconomicEvent.event_key == body.event_key))
    if exists:
        raise MarketAPIError("DUPLICATE_EVENT_KEY", f"Event key '{body.event_key}' already exists.", status_code=409)
    parsed_time = None
    if body.event_time_utc:
        parsed_time = datetime.fromisoformat(body.event_time_utc.replace("Z", "+00:00")).replace(tzinfo=None)
    ev = MarketEconomicEvent(
        event_key=body.event_key,
        title=body.title,
        category=body.category,
        country=body.country,
        importance=body.importance,
        event_date=body.event_date,
        event_time_utc=parsed_time,
        is_date_verified=body.is_date_verified,
        previous_value=body.previous_value,
        forecast_value=body.forecast_value,
        actual_value=body.actual_value,
        before_scenario=body.before_scenario,
        after_outcome=body.after_outcome,
        description=body.description,
        related_symbols=body.related_symbols,
        related_topic=body.related_topic,
        related_article_id=body.related_article_id,
        source_name=body.source_name,
        source_url=body.source_url,
        is_demo=body.is_demo,
        created_by_user_id=staff.id,
    )
    db.add(ev)
    db.commit()
    db.refresh(ev)
    return ok(serialize_event(ev), "Calendar event created", status_code=201)


@router.patch("/events/{event_id}")
async def admin_update_event(
    event_id: int,
    body: AdminEventUpdateRequest,
    db: Session = Depends(get_db),
    _staff: AuthenticatedUser = Depends(require_staff_user),
):
    ev = db.get(MarketEconomicEvent, event_id)
    if not ev:
        raise MarketAPIError("EVENT_NOT_FOUND", f"Event {event_id} not found.", status_code=404)
    updates = body.model_dump(exclude_unset=True)
    for k, v in updates.items():
        setattr(ev, k, v)
    db.commit()
    db.refresh(ev)
    return ok(serialize_event(ev), "Calendar event updated")


@router.delete("/events/{event_id}")
async def admin_delete_event(
    event_id: int,
    db: Session = Depends(get_db),
    _staff: AuthenticatedUser = Depends(require_staff_user),
):
    ev = db.get(MarketEconomicEvent, event_id)
    if not ev:
        raise MarketAPIError("EVENT_NOT_FOUND", f"Event {event_id} not found.", status_code=404)
    db.delete(ev)
    db.commit()
    return ok({"deleted_id": event_id}, "Calendar event deleted")


@router.get("/analytics")
async def admin_analytics(
    db: Session = Depends(get_db),
    _staff: AuthenticatedUser = Depends(require_staff_user),
):
    data = {
        "instruments_count": db.scalar(select(func.count(MarketInstrument.id))) or 0,
        "historical_bars_count": db.scalar(select(func.count(MarketHistoricalPrice.id))) or 0,
        "watchlists_count": db.scalar(select(func.count(MarketWatchlist.id))) or 0,
        "portfolios_count": db.scalar(select(func.count(MarketPortfolio.id))) or 0,
        "transactions_count": db.scalar(select(func.count(MarketTransaction.id))) or 0,
        "economic_events_count": db.scalar(select(func.count(MarketEconomicEvent.id))) or 0,
        "detective_analyses_count": db.scalar(select(func.count(MarketMovementAnalysis.id))) or 0,
    }
    return ok(data, "Market service analytics loaded")


@router.get("/freshness")
async def admin_freshness(
    db: Session = Depends(get_db),
    _staff: AuthenticatedUser = Depends(require_staff_user),
):
    settings = get_settings()
    quotes = list(db.scalars(select(MarketCurrentQuote).order_by(MarketCurrentQuote.updated_at.desc()).limit(25)).all())
    latest_ts = max((q.quote_timestamp for q in quotes), default=None)
    demo_count = sum(1 for q in quotes if q.is_demo)
    data = {
        "provider_mode": settings.market_data_provider,
        "demo_auth_enabled": settings.demo_auth_enabled and not settings.is_production,
        "latest_quote_timestamp": iso_utc(latest_ts),
        "sample_quotes_checked": len(quotes),
        "sample_demo_quotes": demo_count,
        "checked_at": iso_utc(utc_now()),
    }
    return ok(data, "Data freshness report loaded")


@router.post("/refresh")
async def admin_trigger_refresh(
    _staff: AuthenticatedUser = Depends(require_staff_user),
):
    provider = get_provider()
    return ok(
        {
            "provider": provider.name,
            "is_demo": provider.is_demo,
            "status": "offline_fixtures_current" if provider.is_demo else "refresh_adapter_ready",
            "triggered_at": iso_utc(utc_now()),
        },
        "Refresh status reported",
    )
