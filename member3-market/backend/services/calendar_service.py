"""Economic & Corporate Calendar service (filters, ICS export, reminders, staff CRUD)."""
from __future__ import annotations

from datetime import date, datetime, timedelta, timezone
from typing import Any, Optional

from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.models.market import MarketEconomicEvent, MarketEventReminder
from backend.utils.envelopes import MarketAPIError
from backend.utils.formatting import iso_utc, to_ist_str


def serialize_event(ev: MarketEconomicEvent, has_reminder: bool = False) -> dict[str, Any]:
    return {
        "id": ev.id,
        "event_key": ev.event_key,
        "title": ev.title,
        "category": ev.category,
        "country": ev.country,
        "importance": ev.importance,
        "event_date": ev.event_date.isoformat(),
        "event_time_utc": iso_utc(ev.event_time_utc),
        "event_time_ist": to_ist_str(ev.event_time_utc) if ev.event_time_utc else None,
        "is_date_verified": bool(ev.is_date_verified),
        "previous_value": ev.previous_value,
        "forecast_value": ev.forecast_value,
        "actual_value": ev.actual_value,
        "before_scenario": ev.before_scenario,
        "after_outcome": ev.after_outcome,
        "description": ev.description,
        "related_symbols": ev.related_symbols or [],
        "related_topic": ev.related_topic,
        "related_article_id": ev.related_article_id,
        "source_name": ev.source_name,
        "source_url": ev.source_url,
        "is_demo": bool(ev.is_demo),
        "has_reminder": has_reminder,
    }


def list_events(
    db: Session,
    view: str = "month",
    anchor_date: Optional[date] = None,
    start_date: Optional[date] = None,
    end_date: Optional[date] = None,
    country: Optional[str] = None,
    category: Optional[str] = None,
    importance: Optional[str] = None,
    q: Optional[str] = None,
    user_id: Optional[int] = None,
) -> dict[str, Any]:
    stmt = select(MarketEconomicEvent)

    if start_date and end_date:
        sd, ed = start_date, end_date
    elif anchor_date:
        v = view.lower()
        if v == "day":
            sd, ed = anchor_date, anchor_date
        elif v == "week":
            sd = anchor_date - timedelta(days=anchor_date.weekday())
            ed = sd + timedelta(days=6)
        else:  # month
            sd = anchor_date.replace(day=1)
            next_m = (sd.replace(day=28) + timedelta(days=4)).replace(day=1)
            ed = next_m - timedelta(days=1)
    else:
        sd, ed = None, None

    if sd is not None:
        stmt = stmt.where(MarketEconomicEvent.event_date >= sd)
    if ed is not None:
        stmt = stmt.where(MarketEconomicEvent.event_date <= ed)
    if country:
        stmt = stmt.where(MarketEconomicEvent.country == country.upper())
    if category:
        stmt = stmt.where(MarketEconomicEvent.category == category.lower())
    if importance:
        stmt = stmt.where(MarketEconomicEvent.importance == importance.lower())

    rows = list(db.scalars(stmt.order_by(MarketEconomicEvent.event_date.asc(), MarketEconomicEvent.id.asc())).all())
    if q:
        needle = q.strip().lower()
        rows = [
            ev for ev in rows
            if needle in ev.title.lower()
            or needle in (ev.description or "").lower()
            or any(needle in s.lower() for s in (ev.related_symbols or []))
        ]

    rem_ids: set[int] = set()
    if user_id:
        rem_ids = set(
            db.scalars(
                select(MarketEventReminder.event_id).where(
                    MarketEventReminder.user_id == user_id,
                    MarketEventReminder.is_active.is_(True),
                )
            ).all()
        )

    return {
        "view": view,
        "window": {
            "start_date": sd.isoformat() if sd else None,
            "end_date": ed.isoformat() if ed else None,
        },
        "count": len(rows),
        "events": [serialize_event(ev, has_reminder=(ev.id in rem_ids)) for ev in rows],
    }


def get_event_detail(db: Session, event_id: int, user_id: Optional[int] = None) -> dict[str, Any]:
    ev = db.get(MarketEconomicEvent, event_id)
    if not ev:
        raise MarketAPIError("EVENT_NOT_FOUND", f"Calendar event {event_id} was not found.", status_code=404)
    has_rem = False
    if user_id:
        rem = db.scalar(
            select(MarketEventReminder).where(
                MarketEventReminder.user_id == user_id,
                MarketEventReminder.event_id == event_id,
                MarketEventReminder.is_active.is_(True),
            )
        )
        has_rem = rem is not None
    return serialize_event(ev, has_reminder=has_rem)


def build_ics_export(db: Session, event_id: int) -> tuple[str, str]:
    ev = db.get(MarketEconomicEvent, event_id)
    if not ev:
        raise MarketAPIError("EVENT_NOT_FOUND", f"Calendar event {event_id} was not found.", status_code=404)

    summary = ev.title.replace("\n", " ").replace(",", "\\,").replace(";", "\\;")
    desc_parts = [ev.description or ""]
    if ev.is_demo:
        desc_parts.append("[DEMO / SIMULATED ENTRY]")
    if ev.source_name:
        desc_parts.append(f"Source: {ev.source_name}")
    description = "\\n".join(p for p in desc_parts if p).replace(",", "\\,").replace(";", "\\;")

    if ev.event_time_utc:
        dt_start = ev.event_time_utc.strftime("%Y%m%dT%H%M%SZ")
        dt_end = (ev.event_time_utc + timedelta(hours=1)).strftime("%Y%m%dT%H%M%SZ")
        dt_lines = [f"DTSTART:{dt_start}", f"DTEND:{dt_end}"]
    else:
        dt_start = ev.event_date.strftime("%Y%m%d")
        dt_end = (ev.event_date + timedelta(days=1)).strftime("%Y%m%d")
        dt_lines = [f"DTSTART;VALUE=DATE:{dt_start}", f"DTEND;VALUE=DATE:{dt_end}"]

    ics = "\r\n".join([
        "BEGIN:VCALENDAR",
        "VERSION:2.0",
        "PRODID:-//SmartMoney//Market Calendar//EN",
        "BEGIN:VEVENT",
        f"UID:{ev.event_key}@smartmoney.local",
        f"DTSTAMP:{datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')}",
        *dt_lines,
        f"SUMMARY:{summary}",
        f"DESCRIPTION:{description}",
        "END:VEVENT",
        "END:VCALENDAR",
        "",
    ])
    filename = f"{ev.event_key}.ics"
    return filename, ics


def set_reminder(db: Session, user_id: int, event_id: int, remind_before_minutes: int) -> dict[str, Any]:
    ev = db.get(MarketEconomicEvent, event_id)
    if not ev:
        raise MarketAPIError("EVENT_NOT_FOUND", f"Calendar event {event_id} was not found.", status_code=404)
    rem = db.scalar(
        select(MarketEventReminder).where(
            MarketEventReminder.user_id == user_id,
            MarketEventReminder.event_id == event_id,
        )
    )
    if rem:
        rem.remind_before_minutes = remind_before_minutes
        rem.is_active = True
    else:
        rem = MarketEventReminder(
            user_id=user_id,
            event_id=event_id,
            remind_before_minutes=remind_before_minutes,
            is_active=True,
        )
        db.add(rem)
    db.commit()
    return {"event_id": event_id, "remind_before_minutes": remind_before_minutes, "is_active": True}


def delete_reminder(db: Session, user_id: int, event_id: int) -> dict[str, Any]:
    rem = db.scalar(
        select(MarketEventReminder).where(
            MarketEventReminder.user_id == user_id,
            MarketEventReminder.event_id == event_id,
        )
    )
    if not rem:
        raise MarketAPIError("REMINDER_NOT_FOUND", "Reminder not found.", status_code=404)
    db.delete(rem)
    db.commit()
    return {"event_id": event_id, "removed": True}


def list_user_reminders(db: Session, user_id: int) -> list[dict[str, Any]]:
    rows = list(
        db.execute(
            select(MarketEventReminder, MarketEconomicEvent)
            .join(MarketEconomicEvent, MarketEconomicEvent.id == MarketEventReminder.event_id)
            .where(MarketEventReminder.user_id == user_id, MarketEventReminder.is_active.is_(True))
            .order_by(MarketEconomicEvent.event_date.asc())
        ).all()
    )
    return [
        {
            "reminder_id": rem.id,
            "remind_before_minutes": rem.remind_before_minutes,
            "event": serialize_event(ev, has_reminder=True),
        }
        for rem, ev in rows
    ]
