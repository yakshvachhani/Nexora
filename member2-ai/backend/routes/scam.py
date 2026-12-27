"""Financial Scam Detector routes."""

from __future__ import annotations

from typing import Optional

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from backend.database import get_db
from backend.schemas.ai_schemas import ScamCheckRequest, VerifiedUser
from backend.schemas.common import ok_response
from backend.services.scam_service import analyze_scam_text
from backend.services.service_clients import get_optional_user

router = APIRouter(prefix="/scam", tags=["Financial Scam Detector"])


@router.post("/check")
async def check_scam_message(
    body: ScamCheckRequest,
    user: Optional[VerifiedUser] = Depends(get_optional_user),
    db: Session = Depends(get_db),
):
    """Analyze text locally with redaction; never stores raw submissions or opens URLs."""
    result = await analyze_scam_text(
        db,
        raw_text=body.text,
        channel=body.channel,
        language=body.language,
        use_ai_explanation=body.use_ai_explanation,
        user_id=user.id if user else None,
    )
    return ok_response(
        data=result,
        meta={"source": result["ai_provider"], "raw_stored": False, "urls_fetched": False},
    )
