"""Dashboard, News, Explainer, Impact, Bookmarks, Facts, and Member 4 proxy routes."""

from __future__ import annotations

from datetime import datetime
from typing import Optional

from fastapi import APIRouter, Depends, Header, Query
from sqlalchemy import desc, or_
from sqlalchemy.orm import Session

from backend.database import get_db
from backend.models.ai_models import Article, ArticleEntity, ArticleTopic, Bookmark, Category, ContentReport
from backend.schemas.ai_schemas import (
    BookmarkCreateRequest,
    ContentReportCreateRequest,
    ImpactCalculateRequest,
    VerifiedUser,
)
from backend.schemas.common import AppError, ok_response
from backend.services.intelligence_service import (
    build_article_facts,
    build_daily_briefing,
    compute_personalized_impact,
    get_or_generate_explanation,
    localize_article,
)
from backend.services.news_ingestion import refresh_all_sources
from backend.services.service_clients import (
    call_learning_calculator,
    fetch_glossary_term,
    fetch_user_profile,
    get_current_user,
    get_optional_user,
    require_admin_user,
)
from backend.utils.constants import normalize_language, normalize_topic

router = APIRouter(tags=["News & Intelligence"])


def _bookmarked_ids(db: Session, user: Optional[VerifiedUser]) -> set[int]:
    if not user:
        return set()
    rows = db.query(Bookmark.article_id).filter(Bookmark.user_id == user.id).all()
    return {int(r[0]) for r in rows}


def _get_article_or_404(db: Session, article_id: int) -> Article:
    art = (
        db.query(Article)
        .filter(Article.id == article_id, Article.moderation_status == "approved")
        .first()
    )
    if not art:
        raise AppError("NOT_FOUND", f"Article {article_id} not found.", 404)
    return art


@router.get("/dashboard")
async def get_dashboard(
    language: str = Query(default="en"),
    authorization: Optional[str] = Header(default=None),
    user: Optional[VerifiedUser] = Depends(get_optional_user),
    db: Session = Depends(get_db),
):
    """Shared dashboard contract: {briefing, trending_news, recommended_news}."""
    lang = normalize_language(language)
    b_ids = _bookmarked_ids(db, user)

    approved_q = db.query(Article).filter(Article.moderation_status == "approved")
    trending = approved_q.order_by(desc(Article.trending_score), desc(Article.published_at)).limit(5).all()

    recommended = list(trending[:3])
    if user:
        profile, _ = await fetch_user_profile(authorization, user)
        interest_topics = {normalize_topic(t) for t in profile.interests}
        if interest_topics:
            topic_article_ids = (
                db.query(ArticleTopic.article_id)
                .filter(ArticleTopic.topic_slug.in_(interest_topics))
                .subquery()
            )
            matched = (
                approved_q.filter(Article.id.in_(db.query(topic_article_ids.c.article_id)))
                .order_by(desc(Article.published_at))
                .limit(4)
                .all()
            )
            if matched:
                recommended = matched

    briefing = build_daily_briefing(trending, lang)
    has_demo = any(a.is_demo for a in trending)
    return ok_response(
        data={
            "briefing": briefing,
            "trending_news": [localize_article(a, lang, a.id in b_ids) for a in trending],
            "recommended_news": [localize_article(a, lang, a.id in b_ids) for a in recommended],
        },
        meta={
            "source": "smartmoney-member2-ai",
            "is_demo": has_demo,
            "language": lang,
        },
    )


@router.get("/briefing")
def get_daily_briefing(
    language: str = Query(default="en"),
    db: Session = Depends(get_db),
):
    lang = normalize_language(language)
    top = (
        db.query(Article)
        .filter(Article.moderation_status == "approved")
        .order_by(desc(Article.trending_score), desc(Article.published_at))
        .limit(6)
        .all()
    )
    return ok_response(
        data=build_daily_briefing(top, lang),
        meta={"source": "smartmoney-member2-ai", "is_demo": any(a.is_demo for a in top)},
    )


@router.get("/categories")
def list_categories(db: Session = Depends(get_db)):
    cats = db.query(Category).filter(Category.is_active.is_(True)).order_by(Category.name_en).all()
    return ok_response(
        data=[
            {
                "slug": c.slug,
                "name_en": c.name_en,
                "name_hi": c.name_hi,
                "name_gu": c.name_gu,
                "description": c.description,
            }
            for c in cats
        ]
    )


@router.get("/news")
def list_news(
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=12, ge=1, le=50),
    search: Optional[str] = Query(default=None),
    category: Optional[str] = Query(default=None),
    topic: Optional[str] = Query(default=None),
    source: Optional[str] = Query(default=None),
    date_from: Optional[str] = Query(default=None),
    sort: str = Query(default="trending", pattern="^(trending|latest)$"),
    demo_only: Optional[bool] = Query(default=None),
    language: str = Query(default="en"),
    user: Optional[VerifiedUser] = Depends(get_optional_user),
    db: Session = Depends(get_db),
):
    lang = normalize_language(language)
    q = db.query(Article).filter(Article.moderation_status == "approved")

    if search and search.strip():
        like = f"%{search.strip()}%"
        q = q.filter(
            or_(
                Article.title.ilike(like),
                Article.excerpt.ilike(like),
                Article.title_hi.ilike(like),
                Article.title_gu.ilike(like),
            )
        )
    if category and category.strip():
        q = q.filter(Article.category_slug == category.strip())
    if topic and topic.strip():
        norm_t = normalize_topic(topic)
        topic_article_ids = (
            db.query(ArticleTopic.article_id)
            .filter(ArticleTopic.topic_slug == norm_t)
            .subquery()
        )
        q = q.filter(Article.id.in_(db.query(topic_article_ids.c.article_id)))
    if source and source.strip():
        from backend.models.ai_models import NewsSource

        q = q.join(NewsSource).filter(NewsSource.slug == source.strip())
    if demo_only is not None:
        q = q.filter(Article.is_demo.is_(demo_only))
    if date_from:
        try:
            dt = datetime.fromisoformat(date_from.replace("Z", ""))
            q = q.filter(Article.published_at >= dt)
        except ValueError:
            raise AppError("VALIDATION_ERROR", "Invalid date_from format. Use ISO 8601.", 422)

    total = q.count()
    if sort == "latest":
        q = q.order_by(desc(Article.published_at))
    else:
        q = q.order_by(desc(Article.is_featured), desc(Article.trending_score), desc(Article.published_at))

    items = q.offset((page - 1) * page_size).limit(page_size).all()
    b_ids = _bookmarked_ids(db, user)

    return ok_response(
        data={
            "items": [localize_article(a, lang, a.id in b_ids) for a in items],
            "page": page,
            "page_size": page_size,
            "total": total,
            "total_pages": max(1, (total + page_size - 1) // page_size),
        },
        meta={
            "source": "smartmoney-member2-ai",
            "is_demo": any(a.is_demo for a in items),
            "language": lang,
        },
    )


@router.get("/news/company/{symbol}")
def get_company_news(
    symbol: str,
    language: str = Query(default="en"),
    user: Optional[VerifiedUser] = Depends(get_optional_user),
    db: Session = Depends(get_db),
):
    lang = normalize_language(language)
    clean = symbol.strip().lower()
    base = clean.replace(".ns", "")
    entity_article_ids = (
        db.query(ArticleEntity.article_id)
        .filter(
            or_(
                ArticleEntity.normalized_value == clean,
                ArticleEntity.normalized_value.ilike(f"%{base}%"),
            )
        )
        .subquery()
    )
    articles = (
        db.query(Article)
        .filter(
            Article.moderation_status == "approved",
            Article.id.in_(db.query(entity_article_ids.c.article_id)),
        )
        .order_by(desc(Article.published_at))
        .limit(12)
        .all()
    )
    b_ids = _bookmarked_ids(db, user)
    return ok_response(
        data={
            "symbol": symbol.strip().upper(),
            "items": [localize_article(a, lang, a.id in b_ids) for a in articles],
        },
        meta={"is_demo": any(a.is_demo for a in articles)},
    )


@router.post("/news/refresh")
async def manual_refresh_news(
    _admin: VerifiedUser = Depends(require_admin_user),
    db: Session = Depends(get_db),
):
    result = await refresh_all_sources(db)
    return ok_response(data=result, message="News ingestion cycle completed.")


@router.get("/news/{article_id}")
def get_article_detail(
    article_id: int,
    language: str = Query(default="en"),
    user: Optional[VerifiedUser] = Depends(get_optional_user),
    db: Session = Depends(get_db),
):
    lang = normalize_language(language)
    article = _get_article_or_404(db, article_id)
    b_ids = _bookmarked_ids(db, user)
    data = localize_article(article, lang, article.id in b_ids)
    data["facts"] = build_article_facts(article, lang)
    return ok_response(
        data=data,
        meta={"source": "smartmoney-member2-ai", "is_demo": bool(article.is_demo)},
    )


@router.get("/news/{article_id}/facts")
def get_article_facts(
    article_id: int,
    language: str = Query(default="en"),
    db: Session = Depends(get_db),
):
    """Shared contract for Member 4 quiz generation."""
    article = _get_article_or_404(db, article_id)
    return ok_response(
        data=build_article_facts(article, normalize_language(language)),
        meta={"source": "smartmoney-member2-ai", "is_demo": bool(article.is_demo)},
    )


@router.get("/news/{article_id}/related")
def get_related_articles(
    article_id: int,
    language: str = Query(default="en"),
    user: Optional[VerifiedUser] = Depends(get_optional_user),
    db: Session = Depends(get_db),
):
    lang = normalize_language(language)
    article = _get_article_or_404(db, article_id)
    cluster_mates = []
    if article.cluster_id is not None:
        cluster_mates = (
            db.query(Article)
            .filter(
                Article.cluster_id == article.cluster_id,
                Article.id != article.id,
                Article.moderation_status == "approved",
            )
            .order_by(desc(Article.published_at))
            .all()
        )
    topic_mates = (
        db.query(Article)
        .filter(
            Article.primary_topic == article.primary_topic,
            Article.id != article.id,
            Article.moderation_status == "approved",
        )
        .order_by(desc(Article.trending_score))
        .limit(6)
        .all()
    )
    b_ids = _bookmarked_ids(db, user)
    seen = {a.id for a in cluster_mates}
    related = [a for a in topic_mates if a.id not in seen]
    return ok_response(
        data={
            "same_event_coverage": [localize_article(a, lang, a.id in b_ids) for a in cluster_mates],
            "related_topic_articles": [localize_article(a, lang, a.id in b_ids) for a in related],
        }
    )


@router.get("/news/{article_id}/explanation")
async def get_article_explanation(
    article_id: int,
    language: str = Query(default="en"),
    difficulty: str = Query(default="beginner", pattern="^(beginner|intermediate|advanced|eli15)$"),
    user: Optional[VerifiedUser] = Depends(get_optional_user),
    db: Session = Depends(get_db),
):
    article = _get_article_or_404(db, article_id)
    result = await get_or_generate_explanation(
        db,
        article,
        language=language,
        difficulty=difficulty,
        user_id=user.id if user else None,
    )
    return ok_response(
        data=result,
        meta={"source": result["provider"], "is_demo": bool(article.is_demo), "is_fallback": result["is_fallback"]},
    )


@router.get("/news/{article_id}/impact")
async def get_article_impact(
    article_id: int,
    language: str = Query(default="en"),
    perspective: str = Query(default="profile"),
    personalization: bool = Query(default=True),
    authorization: Optional[str] = Header(default=None),
    user: Optional[VerifiedUser] = Depends(get_optional_user),
    db: Session = Depends(get_db),
):
    article = _get_article_or_404(db, article_id)
    is_mock_profile = True
    if user:
        profile, is_mock_profile = await fetch_user_profile(authorization, user)
    else:
        from backend.schemas.ai_schemas import UserProfile

        profile = UserProfile(id=0, personalization_enabled=False)

    impact = compute_personalized_impact(
        db,
        article,
        profile,
        language=language,
        perspective=perspective,
        personalization_enabled=personalization and user is not None,
    )
    return ok_response(
        data=impact,
        meta={
            "source": "smartmoney-member2-ai",
            "is_demo": bool(article.is_demo),
            "profile_is_mock": is_mock_profile,
        },
    )


@router.post("/impact/calculate")
async def proxy_learning_calculator(
    body: ImpactCalculateRequest,
    authorization: Optional[str] = Header(default=None),
):
    """Call Member 4's deterministic calculation APIs without duplicating formulas."""
    res = await call_learning_calculator(body.calc_type, body.payload, authorization=authorization)
    return ok_response(
        data=res,
        meta={"source": res["source"], "is_demo": res["is_mock"]},
    )


@router.get("/glossary/{term}")
async def proxy_glossary(term: str, language: str = Query(default="en")):
    res = await fetch_glossary_term(term, normalize_language(language))
    return ok_response(data=res, meta={"source": res["source"]})


@router.get("/bookmarks")
def list_bookmarks(
    language: str = Query(default="en"),
    user: VerifiedUser = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    lang = normalize_language(language)
    rows = (
        db.query(Bookmark, Article)
        .join(Article, Bookmark.article_id == Article.id)
        .filter(Bookmark.user_id == user.id)
        .order_by(desc(Bookmark.created_at))
        .all()
    )
    return ok_response(
        data=[
            {
                "id": bm.id,
                "article_id": bm.article_id,
                "note": bm.note,
                "created_at": bm.created_at.isoformat() + "Z",
                "article": localize_article(art, lang, True),
            }
            for bm, art in rows
        ]
    )


@router.post("/bookmarks", status_code=201)
def create_bookmark(
    body: BookmarkCreateRequest,
    user: VerifiedUser = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    _get_article_or_404(db, body.article_id)
    existing = (
        db.query(Bookmark)
        .filter(Bookmark.user_id == user.id, Bookmark.article_id == body.article_id)
        .first()
    )
    if existing:
        existing.note = body.note
        db.commit()
        return ok_response(
            data={"id": existing.id, "article_id": existing.article_id, "note": existing.note},
            message="Bookmark updated.",
        )

    bm = Bookmark(user_id=user.id, article_id=body.article_id, note=body.note)
    db.add(bm)
    db.commit()
    db.refresh(bm)
    return ok_response(
        data={"id": bm.id, "article_id": bm.article_id, "note": bm.note},
        message="Bookmark saved.",
    )


@router.delete("/bookmarks/{bookmark_id}")
def delete_bookmark(
    bookmark_id: int,
    user: VerifiedUser = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    bm = db.query(Bookmark).filter(Bookmark.id == bookmark_id, Bookmark.user_id == user.id).first()
    if not bm:
        raise AppError("NOT_FOUND", "Bookmark not found for this user.", 404)
    db.delete(bm)
    db.commit()
    return ok_response(data={"deleted_id": bookmark_id}, message="Bookmark removed.")


@router.post("/news/report", status_code=201)
def report_content(
    body: ContentReportCreateRequest,
    user: VerifiedUser = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    _get_article_or_404(db, body.article_id)
    report = ContentReport(
        article_id=body.article_id,
        reporter_user_id=user.id,
        reason=body.reason.strip(),
        details=body.details.strip() if body.details else None,
        status="open",
    )
    db.add(report)
    db.commit()
    db.refresh(report)
    return ok_response(data={"id": report.id, "status": report.status}, message="Report submitted for staff review.")
