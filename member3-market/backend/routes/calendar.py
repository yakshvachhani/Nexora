"""Economic & Corporate Calendar routes."""
from __future__ import annotations

from datetime import date
from typing import Optional

from fastapi import APIRouter, Depends, Query
from fastapi.responses import Response
from sqlalchemy.orm import Session

from backend.database import get_db
from backend.schemas.market import ReminderRequest
from backend.services import calendar_service
from backend.services.auth import AuthenticatedUser, get_current_user, get_optional_user
from backend.utils.envelopes import ok

router = APIRouter(tags=["Economic Calendar"])


@router.get("/calendar")
async def get_calendar(
    view: str = Query(default="month", pattern="^(day|week|month|all)$"),
    anchor_date: Optional[date] = Query(default=None),
    start_date: Optional[date] = Query(default=None),
    end_date: Optional[date] = Query(default=None),
    country: Optional[str] = None,
    category: Optional[str] = None,
    importance: Optional[str] = None,
    q: Optional[str] = None,
    db: Session = Depends(get_db),
    user: Optional[AuthenticatedUser] = Depends(get_optional_user),
):
    # Default to "all" when no anchor/range given so upcoming and recent demo events display clearly
    effective_anchor = anchor_date if view != "all" else None
    data = calendar_service.list_events(
        db=db,
        view=view,
        anchor_date=effective_anchor,
        start_date=start_date,
        end_date=end_date,
        country=country,
        category=category,
        importance=importance,
        q=q,
        user_id=user.id if user else None,
    )
    return ok(data, "Economic calendar loaded")


@router.get("/calendar/reminders")
async def get_my_reminders(
    db: Session = Depends(get_db),
    user: AuthenticatedUser = Depends(get_current_user),
):
    data = calendar_service.list_user_reminders(db, user.id)
    return ok(data, "Saved event reminders loaded")


@router.get("/events/{event_id}")
async def get_event(
    event_id: int,
    db: Session = Depends(get_db),
    user: Optional[AuthenticatedUser] = Depends(get_optional_user),
):
    data = calendar_service.get_event_detail(db, event_id, user_id=user.id if user else None)
    return ok(data, "Event details loaded")


@router.get("/events/{event_id}/ics")
async def export_event_ics(event_id: int, db: Session = Depends(get_db)):
    filename, ics_content = calendar_service.build_ics_export(db, event_id)
    return Response(
        content=ics_content,
        media_type="text/calendar; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@router.post("/events/{event_id}/reminder", status_code=201)
async def upsert_reminder(
    event_id: int,
    body: ReminderRequest,
    db: Session = Depends(get_db),
    user: AuthenticatedUser = Depends(get_current_user),
):
    data = calendar_service.set_reminder(db, user.id, event_id, body.remind_before_minutes)
    return ok(data, "Event reminder saved", status_code=201)


@router.delete("/events/{event_id}/reminder")
async def remove_reminder(
    event_id: int,
    db: Session = Depends(get_db),
    user: AuthenticatedUser = Depends(get_current_user),
):
    data = calendar_service.delete_reminder(db, user.id, event_id)
    return ok(data, "Event reminder removed")
