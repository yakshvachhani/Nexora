"""Evidence explanation routes for Members 3 & 4 (/explain/* and /quiz/wording)."""

from __future__ import annotations

from typing import Optional

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from backend.database import get_db
from backend.schemas.ai_schemas import EvidenceExplainRequest, QuizWordingRequest, VerifiedUser
from backend.schemas.common import ok_response
from backend.services.intelligence_service import explain_evidence_package, generate_quiz_wording
from backend.services.service_clients import get_optional_user

router = APIRouter(tags=["Cross-Module AI Explanations"])


@router.post("/explain/company")
async def explain_company(
    body: EvidenceExplainRequest,
    user: Optional[VerifiedUser] = Depends(get_optional_user),
    db: Session = Depends(get_db),
):
    data = await explain_evidence_package(
        db,
        feature="company",
        language=body.language,
        evidence=body.evidence,
        user_id=user.id if user else None,
    )
    return ok_response(data=data, meta={"source": data["provider"], "is_demo": data["is_demo_fallback"]})


@router.post("/explain/market")
async def explain_market(
    body: EvidenceExplainRequest,
    user: Optional[VerifiedUser] = Depends(get_optional_user),
    db: Session = Depends(get_db),
):
    data = await explain_evidence_package(
        db,
        feature="market",
        language=body.language,
        evidence=body.evidence,
        user_id=user.id if user else None,
    )
    return ok_response(data=data, meta={"source": data["provider"], "is_demo": data["is_demo_fallback"]})


@router.post("/explain/portfolio")
async def explain_portfolio(
    body: EvidenceExplainRequest,
    user: Optional[VerifiedUser] = Depends(get_optional_user),
    db: Session = Depends(get_db),
):
    data = await explain_evidence_package(
        db,
        feature="portfolio",
        language=body.language,
        evidence=body.evidence,
        user_id=user.id if user else None,
    )
    return ok_response(data=data, meta={"source": data["provider"], "is_demo": data["is_demo_fallback"]})


@router.post("/quiz/wording")
async def quiz_wording(
    body: QuizWordingRequest,
    user: Optional[VerifiedUser] = Depends(get_optional_user),
    db: Session = Depends(get_db),
):
    """Optional AI phrasing ONLY — Member 4 owns quiz creation, validation, and scoring."""
    data = await generate_quiz_wording(
        db,
        topic=body.topic,
        language=body.language,
        approved_facts=body.approved_facts,
        difficulty=body.difficulty,
        user_id=user.id if user else None,
    )
    return ok_response(data=data, meta={"source": data["provider"], "is_fallback": data["is_fallback"]})
