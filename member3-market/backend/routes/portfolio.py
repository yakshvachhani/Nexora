"""Paper Portfolio & Investment Journal routes."""
from __future__ import annotations

from datetime import date
from typing import Optional

from fastapi import APIRouter, Depends, Header, Query
from sqlalchemy.orm import Session

from backend.database import get_db
from backend.schemas.market import (
    JournalCreateRequest,
    JournalFeedbackRequest,
    PortfolioResetRequest,
    TradeRequest,
)
from backend.services import peer_clients, portfolio_service
from backend.services.auth import AuthenticatedUser, get_current_user
from backend.utils.envelopes import ok

router = APIRouter(prefix="/portfolio", tags=["Paper Portfolio & Journal"])


@router.get("")
async def get_portfolio(
    as_of_date: Optional[date] = Query(default=None),
    db: Session = Depends(get_db),
    user: AuthenticatedUser = Depends(get_current_user),
):
    data = portfolio_service.get_portfolio_view(db, user.id, as_of_date=as_of_date)
    return ok(data, "Virtual portfolio loaded", {"is_demo": True, "mode": data["mode"]})


@router.post("/buy")
async def buy_stock(
    body: TradeRequest,
    idempotency_key_header: Optional[str] = Header(default=None, alias="Idempotency-Key"),
    db: Session = Depends(get_db),
    user: AuthenticatedUser = Depends(get_current_user),
):
    idem = body.idempotency_key or idempotency_key_header
    tx = portfolio_service.execute_buy(
        db=db,
        user_id=user.id,
        symbol=body.symbol,
        quantity=body.quantity,
        idempotency_key=idem,
        as_of_date=body.as_of_date,
        note=body.note,
        journal_data=body.journal.model_dump() if body.journal else None,
    )
    msg = "Order replayed from idempotency key" if tx["idempotent_replay"] else "Virtual buy order executed"
    return ok(tx, msg, {"execution_mode": tx["execution_mode"], "idempotent_replay": tx["idempotent_replay"]})


@router.post("/sell")
async def sell_stock(
    body: TradeRequest,
    idempotency_key_header: Optional[str] = Header(default=None, alias="Idempotency-Key"),
    db: Session = Depends(get_db),
    user: AuthenticatedUser = Depends(get_current_user),
):
    idem = body.idempotency_key or idempotency_key_header
    tx = portfolio_service.execute_sell(
        db=db,
        user_id=user.id,
        symbol=body.symbol,
        quantity=body.quantity,
        idempotency_key=idem,
        as_of_date=body.as_of_date,
        note=body.note,
        journal_data=body.journal.model_dump() if body.journal else None,
    )
    msg = "Order replayed from idempotency key" if tx["idempotent_replay"] else "Virtual sell order executed"
    return ok(tx, msg, {"execution_mode": tx["execution_mode"], "idempotent_replay": tx["idempotent_replay"]})


@router.get("/history")
async def get_history(
    limit: int = Query(default=100, ge=1, le=500),
    db: Session = Depends(get_db),
    user: AuthenticatedUser = Depends(get_current_user),
):
    data = portfolio_service.get_portfolio_history(db, user.id, limit=limit)
    return ok(data, "Transaction ledger loaded")


@router.post("/reset")
async def reset_portfolio(
    body: PortfolioResetRequest,
    db: Session = Depends(get_db),
    user: AuthenticatedUser = Depends(get_current_user),
):
    data = portfolio_service.reset_portfolio(db, user.id, confirm=body.confirm)
    return ok(data, "Virtual portfolio reset to ₹1,00,000.00")


@router.get("/journal")
async def get_journal(
    db: Session = Depends(get_db),
    user: AuthenticatedUser = Depends(get_current_user),
):
    data = portfolio_service.list_journal_and_analytics(db, user.id)
    return ok(data, "Investment journal loaded")


@router.post("/journal", status_code=201)
async def create_journal_entry(
    body: JournalCreateRequest,
    db: Session = Depends(get_db),
    user: AuthenticatedUser = Depends(get_current_user),
):
    data = portfolio_service.add_journal_entry(
        db=db,
        user_id=user.id,
        symbol=body.symbol,
        action=body.action,
        reason_category=body.reason_category,
        confidence_level=body.confidence_level,
        thesis_note=body.thesis_note,
    )
    return ok(data, "Journal entry recorded", status_code=201)


@router.post("/journal/feedback")
async def journal_ai_feedback(
    body: JournalFeedbackRequest,
    authorization: Optional[str] = Header(default=None),
    db: Session = Depends(get_db),
    user: AuthenticatedUser = Depends(get_current_user),
):
    anon_stats = portfolio_service.get_anonymized_stats_for_ai(db, user.id)
    feedback = await peer_clients.request_ai_explanation("portfolio", body.language, anon_stats, auth_header=authorization)
    return ok(
        feedback,
        "Anonymized behavioral feedback ready",
        {"privacy": "Only aggregate anonymized statistics were sent; raw journal notes and identity excluded."},
    )
