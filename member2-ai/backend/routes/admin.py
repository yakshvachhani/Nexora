"""Staff-only /admin/* management endpoints for Member 1's admin console."""

from __future__ import annotations

import re

from fastapi import APIRouter, Depends, Query
from sqlalchemy import desc, func
from sqlalchemy.orm import Session

from backend.database import get_db
from backend.models.ai_models import (
    Article,
    Category,
    ContentReport,
    Explanation,
    NewsSource,
    ScamRule,
    SourceReview,
    UsageLog,
)
from backend.schemas.ai_schemas import (
    AdminArticleUpdateRequest,
    AdminCategoryCreateRequest,
    AdminExplanationReviewRequest,
    AdminReportUpdateRequest,
    AdminScamRuleCreateRequest,
    AdminSourceReviewRequest,
    VerifiedUser,
)
from backend.schemas.common import AppError, ok_response
from backend.services.service_clients import require_admin_user

router = APIRouter(prefix="/admin", tags=["Admin (Staff Only)"])


@router.get("/news")
def admin_list_news(
    status: str | None = Query(default=None),
    _admin: VerifiedUser = Depends(require_admin_user),
    db: Session = Depends(get_db),
):
    q = db.query(Article)
    if status:
        q = q.filter(Article.moderation_status == status)
    items = q.order_by(desc(Article.published_at)).limit(100).all()
    return ok_response(
        data=[
            {
                "id": a.id,
                "title": a.title,
                "category_slug": a.category_slug,
                "primary_topic": a.primary_topic,
                "is_featured": a.is_featured,
                "is_demo": a.is_demo,
                "moderation_status": a.moderation_status,
                "published_at": a.published_at.isoformat() + "Z",
            }
            for a in items
        ]
    )


@router.patch("/news/{article_id}")
def admin_update_article(
    article_id: int,
    body: AdminArticleUpdateRequest,
    _admin: VerifiedUser = Depends(require_admin_user),
    db: Session = Depends(get_db),
):
    art = db.query(Article).filter(Article.id == article_id).first()
    if not art:
        raise AppError("NOT_FOUND", "Article not found.", 404)
    if body.is_featured is not None:
        art.is_featured = body.is_featured
    if body.moderation_status is not None:
        art.moderation_status = body.moderation_status
    if body.category_slug is not None:
        art.category_slug = body.category_slug.strip()
    db.commit()
    return ok_response(
        data={
            "id": art.id,
            "is_featured": art.is_featured,
            "moderation_status": art.moderation_status,
            "category_slug": art.category_slug,
        },
        message="Article updated.",
    )


@router.post("/categories", status_code=201)
def admin_create_category(
    body: AdminCategoryCreateRequest,
    _admin: VerifiedUser = Depends(require_admin_user),
    db: Session = Depends(get_db),
):
    slug = body.slug.strip().lower()
    if db.query(Category).filter(Category.slug == slug).first():
        raise AppError("CONFLICT", f"Category '{slug}' already exists.", 409)
    cat = Category(
        slug=slug,
        name_en=body.name_en.strip(),
        name_hi=body.name_hi.strip(),
        name_gu=body.name_gu.strip(),
        description=body.description,
    )
    db.add(cat)
    db.commit()
    return ok_response(data={"id": cat.id, "slug": cat.slug}, message="Category created.")


@router.get("/explanations")
def admin_list_explanations(
    review_status: str | None = Query(default=None),
    _admin: VerifiedUser = Depends(require_admin_user),
    db: Session = Depends(get_db),
):
    q = db.query(Explanation)
    if review_status:
        q = q.filter(Explanation.review_status == review_status)
    rows = q.order_by(desc(Explanation.created_at)).limit(100).all()
    return ok_response(
        data=[
            {
                "id": r.id,
                "article_id": r.article_id,
                "language": r.language,
                "difficulty": r.difficulty,
                "provider": r.provider,
                "is_fallback": r.is_fallback,
                "review_status": r.review_status,
                "created_at": r.created_at.isoformat() + "Z",
            }
            for r in rows
        ]
    )


@router.patch("/explanations/{explanation_id}/review")
def admin_review_explanation(
    explanation_id: int,
    body: AdminExplanationReviewRequest,
    _admin: VerifiedUser = Depends(require_admin_user),
    db: Session = Depends(get_db),
):
    row = db.query(Explanation).filter(Explanation.id == explanation_id).first()
    if not row:
        raise AppError("NOT_FOUND", "Explanation not found.", 404)
    row.review_status = body.review_status
    db.commit()
    return ok_response(data={"id": row.id, "review_status": row.review_status})


@router.get("/reports")
def admin_list_reports(
    status: str | None = Query(default=None),
    _admin: VerifiedUser = Depends(require_admin_user),
    db: Session = Depends(get_db),
):
    q = db.query(ContentReport)
    if status:
        q = q.filter(ContentReport.status == status)
    rows = q.order_by(desc(ContentReport.created_at)).all()
    return ok_response(
        data=[
            {
                "id": r.id,
                "article_id": r.article_id,
                "reporter_user_id": r.reporter_user_id,
                "reason": r.reason,
                "details": r.details,
                "status": r.status,
                "admin_note": r.admin_note,
                "created_at": r.created_at.isoformat() + "Z",
            }
            for r in rows
        ]
    )


@router.patch("/reports/{report_id}")
def admin_update_report(
    report_id: int,
    body: AdminReportUpdateRequest,
    _admin: VerifiedUser = Depends(require_admin_user),
    db: Session = Depends(get_db),
):
    row = db.query(ContentReport).filter(ContentReport.id == report_id).first()
    if not row:
        raise AppError("NOT_FOUND", "Report not found.", 404)
    row.status = body.status
    row.admin_note = body.admin_note
    db.commit()
    return ok_response(data={"id": row.id, "status": row.status})


@router.post("/sources/review", status_code=201)
def admin_review_source(
    body: AdminSourceReviewRequest,
    admin: VerifiedUser = Depends(require_admin_user),
    db: Session = Depends(get_db),
):
    src = db.query(NewsSource).filter(NewsSource.id == body.source_id).first()
    if not src:
        raise AppError("NOT_FOUND", "News source not found.", 404)
    review = SourceReview(
        source_id=src.id,
        reviewer_user_id=admin.id,
        decision=body.decision,
        notes=body.notes,
    )
    src.is_active = body.decision == "approved"
    db.add(review)
    db.commit()
    return ok_response(data={"review_id": review.id, "source_id": src.id, "decision": body.decision})


@router.get("/usage")
def admin_usage_summary(
    _admin: VerifiedUser = Depends(require_admin_user),
    db: Session = Depends(get_db),
):
    rows = (
        db.query(
            UsageLog.feature,
            UsageLog.provider,
            UsageLog.status,
            func.count(UsageLog.id),
            func.coalesce(func.sum(UsageLog.prompt_tokens), 0),
            func.coalesce(func.sum(UsageLog.completion_tokens), 0),
        )
        .group_by(UsageLog.feature, UsageLog.provider, UsageLog.status)
        .all()
    )
    return ok_response(
        data=[
            {
                "feature": r[0],
                "provider": r[1],
                "status": r[2],
                "calls": int(r[3]),
                "prompt_tokens": int(r[4]),
                "completion_tokens": int(r[5]),
            }
            for r in rows
        ]
    )


@router.get("/scam-rules")
def admin_list_scam_rules(
    _admin: VerifiedUser = Depends(require_admin_user),
    db: Session = Depends(get_db),
):
    rows = db.query(ScamRule).order_by(ScamRule.category, ScamRule.rule_code).all()
    return ok_response(
        data=[
            {
                "id": r.id,
                "rule_code": r.rule_code,
                "title": r.title,
                "category": r.category,
                "severity": r.severity,
                "score_weight": r.score_weight,
                "is_active": r.is_active,
            }
            for r in rows
        ]
    )


@router.post("/scam-rules", status_code=201)
def admin_create_scam_rule(
    body: AdminScamRuleCreateRequest,
    _admin: VerifiedUser = Depends(require_admin_user),
    db: Session = Depends(get_db),
):
    try:
        re.compile(body.pattern_regex)
    except re.error as exc:
        raise AppError("VALIDATION_ERROR", f"Invalid regex pattern: {exc}", 422)
    if db.query(ScamRule).filter(ScamRule.rule_code == body.rule_code).first():
        raise AppError("CONFLICT", "Scam rule code already exists.", 409)
    rule = ScamRule(**body.model_dump())
    db.add(rule)
    db.commit()
    return ok_response(data={"id": rule.id, "rule_code": rule.rule_code}, message="Scam rule created.")
