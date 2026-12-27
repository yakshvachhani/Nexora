"""Market Movement Detective routes."""
from __future__ import annotations

from datetime import date
from typing import Optional

from fastapi import APIRouter, Depends, Header, Query
from sqlalchemy.orm import Session

from backend.database import get_db
from backend.schemas.market import ExplainRequest
from backend.services import detective_service, peer_clients
from backend.utils.envelopes import ok
from backend.utils.formatting import iso_utc, utc_now

router = APIRouter(tags=["Market Movement Detective"])


@router.get("/detective/{symbol}")
async def get_detective_analysis(
    symbol: str,
    date_param: Optional[date] = Query(default=None, alias="date"),
    benchmark: str = Query(default="^NSEI"),
    include_ai: bool = Query(default=True),
    language: str = Query(default="en", pattern="^(en|hi|gu)$"),
    authorization: Optional[str] = Header(default=None),
    db: Session = Depends(get_db),
):
    news_bundle = await peer_clients.fetch_company_news(symbol.upper(), auth_header=authorization)
    analysis = detective_service.analyze_movement(
        db=db,
        symbol=symbol,
        analysis_date=date_param,
        benchmark_symbol=benchmark,
        news_articles=news_bundle.get("articles") or [],
        save_snapshot=True,
    )
    if include_ai:
        evidence = {
            "symbol": analysis["symbol"],
            "benchmark_symbol": analysis["benchmark_symbol"],
            "analysis_date": analysis["analysis_date"],
            "data_cut_off_date": analysis["data_cut_off_date"],
            "stock_return_pct": analysis["metrics"]["stock_return_pct"],
            "benchmark_return_pct": analysis["metrics"]["benchmark_return_pct"],
            "sector_return_pct": analysis["metrics"]["sector_return_pct"],
            "volume_ratio": analysis["metrics"]["volume_ratio"],
            "evidence_items": analysis["evidence_items"],
            "missing_evidence": analysis["missing_evidence"],
        }
        analysis["ai_explanation"] = await peer_clients.request_ai_explanation(
            "market", language, evidence, auth_header=authorization
        )
    else:
        analysis["ai_explanation"] = None

    return ok(
        analysis,
        "Movement evidence analysis completed",
        {
            "as_of": iso_utc(utc_now()),
            "data_cut_off_date": analysis["data_cut_off_date"],
            "no_look_ahead_enforced": True,
            "is_demo": analysis["is_demo"],
            "source": analysis["source_name"],
        },
    )


@router.post("/detective/{symbol}/explain")
async def explain_movement(
    symbol: str,
    body: ExplainRequest,
    authorization: Optional[str] = Header(default=None),
    db: Session = Depends(get_db),
):
    news_bundle = await peer_clients.fetch_company_news(symbol.upper(), auth_header=authorization)
    analysis = detective_service.analyze_movement(
        db=db,
        symbol=symbol,
        analysis_date=body.date,
        benchmark_symbol=body.benchmark,
        news_articles=news_bundle.get("articles") or [],
        save_snapshot=False,
    )
    evidence = {
        "symbol": analysis["symbol"],
        "benchmark_symbol": analysis["benchmark_symbol"],
        "analysis_date": analysis["analysis_date"],
        "stock_return_pct": analysis["metrics"]["stock_return_pct"],
        "benchmark_return_pct": analysis["metrics"]["benchmark_return_pct"],
        "sector_return_pct": analysis["metrics"]["sector_return_pct"],
        "volume_ratio": analysis["metrics"]["volume_ratio"],
        "evidence_items": analysis["evidence_items"],
        "missing_evidence": analysis["missing_evidence"],
    }
    explanation = await peer_clients.request_ai_explanation("market", body.language, evidence, auth_header=authorization)
    return ok(explanation, "Movement explanation ready", {"provider_status": explanation.get("provider_status")})
