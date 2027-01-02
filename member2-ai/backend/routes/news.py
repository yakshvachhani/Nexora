"""Dashboard, News, Explainer, Impact, Bookmarks, Facts, and Member 4 proxy routes."""

from __future__ import annotations

from datetime import datetime
import time
from typing import Any, Dict, Optional, Tuple

from fastapi import APIRouter, Depends, Header, Query
from sqlalchemy import desc, or_, select
from sqlalchemy.orm import Session, joinedload, selectinload

from backend.database import get_db
from backend.models.ai_models import Article, ArticleEntity, ArticleTopic, Bookmark, Category, ContentReport
from backend.schemas.ai_schemas import (
    BookmarkCreateRequest,
    ContentReportCreateRequest,
    ImpactCalculateRequest,
    LiveExplainRequest,
    LiveImpactRequest,
    VerifiedUser,
)
from backend.schemas.common import AppError, ok_response
from backend.services.ai_provider import generate_chat_reply_with_fallback
from backend.services.intelligence_service import (
    build_article_facts,
    build_daily_briefing,
    compute_personalized_impact,
    get_or_generate_explanation,
    localize_article,
)
from backend.services.live_news import build_live_article_fallback_explanation, get_live_news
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

# Lightweight in-memory TTL caches so remote Postgres latency never freezes the UI
_RESPONSE_CACHE: Dict[str, Tuple[float, Any]] = {}
_CACHE_TTL_SHORT = 120.0
_CACHE_TTL_LONG = 300.0


def _cache_get(key: str, ttl: float) -> Optional[Any]:
    hit = _RESPONSE_CACHE.get(key)
    if hit and (time.monotonic() - hit[0]) < ttl:
        return hit[1]
    return None


def _cache_set(key: str, value: Any) -> Any:
    _RESPONSE_CACHE[key] = (time.monotonic(), value)
    return value


def _with_article_loads(q):
    """Eager-load relationships to eliminate N+1 SQL round-trips."""
    return q.options(
        joinedload(Article.source),
        selectinload(Article.topics),
        selectinload(Article.entities),
    )


def _bookmarked_ids(db: Session, user: Optional[VerifiedUser]) -> set[int]:
    if not user:
        return set()
    rows = db.query(Bookmark.article_id).filter(Bookmark.user_id == user.id).all()
    return {int(r[0]) for r in rows}


def _get_article_or_404(db: Session, article_id: int) -> Article:
    art = (
        _with_article_loads(db.query(Article))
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
    cache_key = f"dashboard:{lang}:{user.id if user else 0}"
    cached = _cache_get(cache_key, _CACHE_TTL_SHORT)
    if cached is not None:
        return ok_response(
            data=cached,
            meta={"source": "smartmoney-member2-ai", "cached": True, "language": lang},
        )

    b_ids = _bookmarked_ids(db, user)

    approved_q = _with_article_loads(db.query(Article)).filter(Article.moderation_status == "approved")
    trending = approved_q.order_by(desc(Article.trending_score), desc(Article.published_at)).limit(5).all()

    recommended = list(trending[:3])
    if user:
        profile, _ = await fetch_user_profile(authorization, user)
        interest_topics = {normalize_topic(t) for t in profile.interests}
        if interest_topics:
            topic_article_ids = select(ArticleTopic.article_id).where(
                ArticleTopic.topic_slug.in_(interest_topics)
            )
            matched = (
                approved_q.filter(Article.id.in_(topic_article_ids))
                .order_by(desc(Article.published_at))
                .limit(4)
                .all()
            )
            if matched:
                recommended = matched

    briefing = build_daily_briefing(trending, lang)
    # Enrich daily briefing with real-time headlines when reachable
    try:
        live = await get_live_news(language=lang, limit=3)
        if live.get("is_live") and live.get("items"):
            live_highlights = [f"[LIVE] {it['title']} ({it['source']['name']})" for it in live["items"][:3]]
            briefing = {
                **briefing,
                "live_headline_count": live.get("total", 0),
                "live_fetched_at": live.get("fetched_at"),
                "live_highlights": live_highlights,
                "highlights": live_highlights + (briefing.get("highlights") or [])[:2],
            }
    except Exception:
        pass

    has_demo = any(a.is_demo for a in trending)
    payload = {
        "briefing": briefing,
        "trending_news": [localize_article(a, lang, a.id in b_ids) for a in trending],
        "recommended_news": [localize_article(a, lang, a.id in b_ids) for a in recommended],
    }
    _cache_set(cache_key, payload)
    return ok_response(
        data=payload,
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
    cache_key = f"briefing:{lang}"
    cached = _cache_get(cache_key, _CACHE_TTL_SHORT)
    if cached is not None:
        return ok_response(data=cached, meta={"source": "smartmoney-member2-ai", "cached": True})

    top = (
        _with_article_loads(db.query(Article))
        .filter(Article.moderation_status == "approved")
        .order_by(desc(Article.trending_score), desc(Article.published_at))
        .limit(6)
        .all()
    )
    data = _cache_set(cache_key, build_daily_briefing(top, lang))
    return ok_response(
        data=data,
        meta={"source": "smartmoney-member2-ai", "is_demo": any(a.is_demo for a in top)},
    )


@router.get("/categories")
def list_categories(db: Session = Depends(get_db)):
    cached = _cache_get("categories", _CACHE_TTL_LONG)
    if cached is not None:
        return ok_response(data=cached, meta={"cached": True})
    cats = db.query(Category).filter(Category.is_active.is_(True)).order_by(Category.name_en).all()
    data = [
        {
            "slug": c.slug,
            "name_en": c.name_en,
            "name_hi": c.name_hi,
            "name_gu": c.name_gu,
            "description": c.description,
        }
        for c in cats
    ]
    _cache_set("categories", data)
    return ok_response(data=data)


@router.get("/news/live")
async def list_live_news(
    language: str = Query(default="en"),
    topic: Optional[str] = Query(default=None),
    source: Optional[str] = Query(default=None),
    search: Optional[str] = Query(default=None),
    limit: int = Query(default=24, ge=1, le=50),
    refresh: bool = Query(default=False),
):
    """Real-time Indian financial news via free public RSS feeds (no API key needed)."""
    data = await get_live_news(
        language=language,
        topic=topic,
        source_slug=source,
        search=search,
        limit=limit,
        force_refresh=refresh,
    )
    return ok_response(
        data=data,
        meta={
            "source": "live-rss-aggregator",
            "is_live": data["is_live"],
            "feeds_ok": data["feeds_ok"],
            "feeds_total": data["feeds_total"],
        },
    )


@router.post("/news/live/refresh")
async def refresh_live_news_cache(language: str = Query(default="en")):
    """Force-refresh real-time RSS cache across configured Indian financial feeds."""
    data = await get_live_news(language=language, limit=24, force_refresh=True)
    return ok_response(
        data=data,
        message=f"Refreshed {data['feeds_ok']}/{data['feeds_total']} live feeds ({data['total']} stories).",
        meta={"source": "live-rss-aggregator", "is_live": data["is_live"]},
    )


@router.post("/news/live/explain")
async def explain_live_article(
    body: LiveExplainRequest,
    user: Optional[VerifiedUser] = Depends(get_optional_user),
    db: Session = Depends(get_db),
):
    """Structured Reported-Facts / Interpretations / Scenarios explainer for any live headline."""
    lang = normalize_language(body.language)
    fallback = build_live_article_fallback_explanation(
        title=body.title,
        excerpt=body.excerpt,
        source_name=body.source_name,
        topic=normalize_topic(body.topic),
        sentiment=body.sentiment,
    )
    # Upgrade seamlessly when a free-tier LLM key (Gemini/Groq/OpenRouter) is configured
    system_instruction = (
        "You are SmartMoney's financial news educator in India. Explain the live headline concisely in plain text (no HTML). "
        "Structure with: What Happened, Why It Matters, Key Terms, and One Caution. Never give buy/sell advice. "
        f"Respond in language code: {lang}."
    )
    ai_summary, provider, model_name, is_fallback = await generate_chat_reply_with_fallback(
        db,
        language=lang,
        system_instruction=system_instruction,
        untrusted_context=f"Source: {body.source_name}\nHeadline: {body.title}\nExcerpt: {body.excerpt}",
        user_id=user.id if user else None,
        fallback_text=fallback["what_happened"] + "\n\n" + fallback["why_it_matters"],
    )
    return ok_response(
        data={
            "title": body.title,
            "source_name": body.source_name,
            "canonical_url": body.canonical_url,
            "provider": "smartmoney_free_explainer" if is_fallback else provider,
            "model_name": model_name,
            "is_fallback": is_fallback,
            "explanation": {
                **fallback,
                "ai_narrative": ai_summary if not is_fallback else None,
            },
        },
        meta={"source": provider, "is_fallback": is_fallback},
    )


@router.post("/news/live/impact")
async def compute_live_article_impact(
    body: LiveImpactRequest,
    authorization: Optional[str] = Header(default=None),
    user: Optional[VerifiedUser] = Depends(get_optional_user),
):
    """Compute dynamic personalized financial impact for ANY selected live RSS article."""
    from datetime import datetime, timezone
    from types import SimpleNamespace
    from backend.schemas.ai_schemas import UserProfile
    from backend.services.intelligence_service import build_perspectives, build_surat_local_impact

    lang = normalize_language(body.language)
    topic = normalize_topic(body.topic)
    if user:
        profile, is_mock_profile = await fetch_user_profile(authorization, user)
    else:
        profile = UserProfile(id=0, personalization_enabled=False)
        is_mock_profile = True

    hay = f"{body.title} {body.excerpt}".lower()
    detected_entities = []
    for kw in ("surat", "diamonds", "textiles", "rbi", "sebi"):
        if kw in hay:
            detected_entities.append(SimpleNamespace(entity_type="keyword", entity_value=kw, normalized_value=kw))

    # Lightweight read-only article proxy (never written to DB) so we reuse the exact same logic
    pseudo_article = SimpleNamespace(
        id=0,
        primary_topic=topic,
        title=body.title,
        excerpt=body.excerpt or body.title,
        is_demo=False,
        entities=detected_entities,
        topics=[],
        published_at=datetime.now(timezone.utc),
    )

    perspectives = build_perspectives(pseudo_article, lang)
    matched_factors = []
    if body.personalization and user is not None and profile.personalization_enabled and body.perspective == "profile":
        interests = {normalize_topic(t) for t in (profile.interests or [])}
        if topic in interests:
            matched_factors.append(f"Interest match: {topic.replace('_', ' ')}")
        loans = [str(l).lower() for l in (profile.loans or [])]
        if topic in {"interest_rates", "banking"} and any(l in {"home", "education", "business", "personal"} for l in loans):
            matched_factors.append("Active loan profile match")
        if topic in {"inflation", "commodities"}:
            matched_factors.append("Everyday household expense sensitivity")
        if topic in {"stock_market", "ipo", "mutual_funds"} and (profile.risk_preference or "").lower() in {"moderate", "high", "aggressive"}:
            matched_factors.append(f"Investor risk preference: {profile.risk_preference}")
        if (profile.city or "").strip().lower() == "surat" and any(k in f"{body.title} {body.excerpt}".lower() for k in ("surat", "diamond", "textile", "export", "tariff", "crude", "rupee", "msme")):
            matched_factors.append("Local city relevance: Surat")
        relevance = "High" if len(matched_factors) >= 2 else ("Medium" if len(matched_factors) == 1 else "Low")
    else:
        selected = next((p for p in perspectives if p["id"] == body.perspective), None)
        relevance = selected["relevance"] if selected else "Medium"

    topic_label = topic.replace("_", " ").title()
    effects_breakdown = {
        "short_term_wallet": (
            f"Direct immediate impact from '{body.source_name}' depends on whether you hold {topic_label.lower()}-linked loans, stocks, or monthly expenses."
        ),
        "savings_and_investing": (
            f"Market sentiment hint is {body.sentiment.title()}. Review fundamentals and diversify across long-term goals rather than reacting to one headline."
        ),
        "what_to_verify": (
            "Cross-check official filings/rates (RBI, SEBI, or company announcements) and test numbers in the calculators below before deciding."
        ),
    }

    if topic == "interest_rates":
        suggested_calc = {
            "type": "emi",
            "title": "Compare Loan EMI Impact",
            "default_payload": {"principal": 500000, "annual_rate": 8.5, "months": 60, "rate_change": 0.25},
            "route": "/calculators/emi?rate=8.5&change=0.25",
        }
        policy_note = "Policy benchmark moves affect floating loans only when your lender resets its benchmark-linked rate."
    elif topic in {"inflation", "commodities"}:
        suggested_calc = {
            "type": "expense-impact",
            "title": "Test Monthly Expense Impact (+5%, +10%, +15%)",
            "default_payload": {"monthly_expense": 4000, "percentage_change": 10},
            "route": "/calculators/expense-impact",
        }
        policy_note = "Global commodity and inflation prints flow into retail bills with taxes, supply chains, and lags."
    else:
        suggested_calc = {
            "type": "budget",
            "title": "Check Household Budget Ratios",
            "default_payload": {"monthly_income": 60000, "monthly_expenses": 35000, "monthly_investments": 12000},
            "route": "/calculators/budget",
        }
        policy_note = None

    local_economy = build_surat_local_impact(pseudo_article)

    return ok_response(
        data={
            "is_live": True,
            "is_demo": False,
            "title": body.title,
            "excerpt": body.excerpt,
            "source_name": body.source_name,
            "canonical_url": body.canonical_url,
            "primary_topic": topic,
            "sentiment": body.sentiment,
            "language": lang,
            "personalization_mode": "personalized" if (body.personalization and user is not None and profile.personalization_enabled and body.perspective == "profile") else f"perspective:{body.perspective}",
            "relevance_label": relevance,
            "matched_factors": matched_factors,
            "policy_vs_lender_note": policy_note,
            "effects_breakdown": effects_breakdown,
            "perspectives": perspectives,
            "suggested_calculator": suggested_calc,
            "local_economy": local_economy,
        },
        meta={"source": "smartmoney-live-impact", "is_demo": False, "profile_is_mock": is_mock_profile},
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
        topic_article_ids = select(ArticleTopic.article_id).where(
            ArticleTopic.topic_slug == norm_t
        )
        q = q.filter(Article.id.in_(topic_article_ids))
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

    is_default_query = not (search or category or topic or source or date_from or demo_only is not None)
    if is_default_query:
        cache_key = f"news_base:{lang}:{sort}:{page}:{page_size}"
        cached = _cache_get(cache_key, _CACHE_TTL_SHORT)
        if cached is not None:
            b_ids = _bookmarked_ids(db, user)
            patched_items = [{**it, "is_bookmarked": it["id"] in b_ids} for it in cached["items"]]
            return ok_response(
                data={**cached, "items": patched_items},
                meta={"source": "smartmoney-member2-ai", "cached": True, "language": lang},
            )

    total = q.count()
    if sort == "latest":
        q = q.order_by(desc(Article.published_at))
    else:
        q = q.order_by(desc(Article.is_featured), desc(Article.trending_score), desc(Article.published_at))

    items = _with_article_loads(q).offset((page - 1) * page_size).limit(page_size).all()
    b_ids = _bookmarked_ids(db, user)

    base_payload = {
        "items": [localize_article(a, lang, False) for a in items],
        "page": page,
        "page_size": page_size,
        "total": total,
        "total_pages": max(1, (total + page_size - 1) // page_size),
    }
    if is_default_query:
        _cache_set(f"news_base:{lang}:{sort}:{page}:{page_size}", base_payload)

    payload = {
        **base_payload,
        "items": [{**it, "is_bookmarked": it["id"] in b_ids} for it in base_payload["items"]],
    }

    return ok_response(
        data=payload,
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
    entity_article_ids = select(ArticleEntity.article_id).where(
        or_(
            ArticleEntity.normalized_value == clean,
            ArticleEntity.normalized_value.ilike(f"%{base}%"),
        )
    )
    articles = (
        _with_article_loads(db.query(Article))
        .filter(
            Article.moderation_status == "approved",
            Article.id.in_(entity_article_ids),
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
            _with_article_loads(db.query(Article))
            .filter(
                Article.cluster_id == article.cluster_id,
                Article.id != article.id,
                Article.moderation_status == "approved",
            )
            .order_by(desc(Article.published_at))
            .all()
        )
    topic_mates = (
        _with_article_loads(db.query(Article))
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
        .options(joinedload(Article.source), selectinload(Article.topics), selectinload(Article.entities))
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
