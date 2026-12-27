"""Permitted financial news ingestion (RSS + GDELT) with deduplication & clustering.

Rules respected:
- Fetches only permitted public feeds (RBI/SEBI/GDELT metadata & RSS excerpts).
- Never bypasses paywalls or copies unlicensed full articles.
- Deduplicates strictly by SHA-256 canonical URL hash.
- Treats external feed titles and summaries as untrusted plain text.
"""

from __future__ import annotations

import logging
import re
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from typing import Any, Dict, List

import feedparser
import httpx
from sqlalchemy.orm import Session

from backend.config import get_settings
from backend.models.ai_models import Article, ArticleTopic, NewsCluster, NewsSource
from backend.utils.constants import normalize_topic
from backend.utils.security import canonical_url_hash, is_safe_http_url, sanitize_untrusted_text

logger = logging.getLogger(__name__)


def _strip_html(raw: str) -> str:
    return sanitize_untrusted_text(re.sub(r"<[^>]+>", " ", raw or ""), max_chars=900)


def _infer_topic(text: str) -> str:
    lower = (text or "").lower()
    checks = [
        ("repo", "interest_rates"),
        ("interest rate", "interest_rates"),
        ("monetary policy", "interest_rates"),
        ("inflation", "inflation"),
        ("cpi", "inflation"),
        ("ipo", "ipo"),
        ("mutual fund", "mutual_funds"),
        ("sip", "mutual_funds"),
        ("rupee", "currency"),
        ("usd/inr", "currency"),
        ("forex", "currency"),
        ("crude", "commodities"),
        ("oil", "commodities"),
        ("gold", "commodities"),
        ("gst", "taxation"),
        ("tax", "taxation"),
        ("scam", "financial_safety"),
        ("fraud", "financial_safety"),
        ("cyber", "financial_safety"),
        ("bank", "banking"),
        ("rbi", "banking"),
        ("sebi", "stock_market"),
        ("nifty", "stock_market"),
        ("sensex", "stock_market"),
        ("tariff", "global_economy"),
        ("fed", "global_economy"),
    ]
    for keyword, topic in checks:
        if keyword in lower:
            return topic
    return "personal_finance"


def _cluster_key(title: str, topic: str) -> str:
    words = [w for w in re.findall(r"[a-z0-9]+", title.lower()) if len(w) > 3]
    sig = "-".join(sorted(words[:5])) if words else "general"
    return f"{topic}-{sig}"[:120]


def _parse_pub_date(raw: str | None) -> datetime:
    if not raw:
        return datetime.now(timezone.utc).replace(tzinfo=None)
    try:
        dt = parsedate_to_datetime(raw)
        if dt.tzinfo is not None:
            dt = dt.astimezone(timezone.utc).replace(tzinfo=None)
        return dt
    except Exception:
        return datetime.now(timezone.utc).replace(tzinfo=None)


def ingest_articles_batch(
    db: Session,
    source: NewsSource,
    raw_items: List[Dict[str, Any]],
) -> Dict[str, int]:
    """Insert deduplicated, topic-normalized, clustered articles from one source."""
    inserted = 0
    skipped = 0
    for item in raw_items:
        url = str(item.get("url") or "").strip()
        title = _strip_html(str(item.get("title") or ""))[:350]
        if not title or not is_safe_http_url(url):
            skipped += 1
            continue

        url_hash = canonical_url_hash(url)
        if db.query(Article).filter(Article.canonical_url_hash == url_hash).first():
            skipped += 1
            continue

        excerpt = _strip_html(str(item.get("excerpt") or title))[:800]
        topic = normalize_topic(_infer_topic(f"{title} {excerpt}"))
        pub_dt = item.get("published_at") or datetime.now(timezone.utc).replace(tzinfo=None)

        ckey = _cluster_key(title, topic)
        cluster = db.query(NewsCluster).filter(NewsCluster.cluster_key == ckey).first()
        if not cluster:
            cluster = NewsCluster(
                cluster_key=ckey,
                canonical_title=title[:300],
                primary_topic=topic,
                summary_short=excerpt[:450],
                article_count=1,
                first_seen_at=pub_dt,
                last_seen_at=pub_dt,
            )
            db.add(cluster)
            db.flush()
        else:
            cluster.article_count += 1
            if pub_dt > cluster.last_seen_at:
                cluster.last_seen_at = pub_dt

        words = max(1, len(excerpt.split()))
        article = Article(
            canonical_url_hash=url_hash,
            source_id=source.id,
            cluster_id=cluster.id,
            category_slug="rbi_policy" if topic == "interest_rates" else ("safety" if topic == "financial_safety" else "markets"),
            primary_topic=topic,
            title=title,
            excerpt=excerpt,
            canonical_url=url,
            author=sanitize_untrusted_text(str(item.get("author") or source.name), 120),
            language="en",
            reading_time_minutes=max(2, min(8, round(words / 180) + 1)),
            trending_score=55.0,
            is_featured=False,
            is_demo=False,
            version=1,
            moderation_status="approved",
            verified_facts_json=[f"Headline reported by {source.name}."],
            key_numbers_json=[],
            definitions_json=[],
            published_at=pub_dt,
            ingested_at=datetime.now(timezone.utc).replace(tzinfo=None),
        )
        db.add(article)
        db.flush()
        db.add(ArticleTopic(article_id=article.id, topic_slug=topic))
        inserted += 1

    source.last_fetched_at = datetime.now(timezone.utc).replace(tzinfo=None)
    db.commit()
    return {"inserted": inserted, "skipped": skipped}


async def refresh_all_sources(db: Session) -> Dict[str, Any]:
    """Fetch active RSS and GDELT sources safely with explicit error handling."""
    settings = get_settings()
    sources = db.query(NewsSource).filter(NewsSource.is_active.is_(True), NewsSource.source_type != "demo").all()
    results: List[Dict[str, Any]] = []
    total_inserted = 0
    total_skipped = 0

    async with httpx.AsyncClient(timeout=settings.news_http_timeout_seconds, follow_redirects=True) as client:
        for src in sources:
            if not src.feed_url:
                continue
            try:
                if src.source_type in {"rss", "official"} and settings.rss_enabled:
                    resp = await client.get(src.feed_url, headers={"User-Agent": "SmartMoney-Member2-Reader/1.0"})
                    resp.raise_for_status()
                    parsed = feedparser.parse(resp.text)
                    items = [
                        {
                            "title": entry.get("title", ""),
                            "url": entry.get("link", ""),
                            "excerpt": entry.get("summary", ""),
                            "published_at": _parse_pub_date(entry.get("published") or entry.get("updated")),
                        }
                        for entry in (parsed.entries or [])[:15]
                    ]
                    stats = ingest_articles_batch(db, src, items)
                    total_inserted += stats["inserted"]
                    total_skipped += stats["skipped"]
                    results.append({"source": src.slug, "status": "ok", **stats})

                elif src.source_type == "gdelt" and settings.gdelt_enabled:
                    resp = await client.get(
                        src.feed_url,
                        params={
                            "query": "(India OR RBI OR SEBI OR Sensex OR Nifty) (finance OR economy OR inflation)",
                            "mode": "ArtList",
                            "maxrecords": "12",
                            "format": "json",
                        },
                    )
                    resp.raise_for_status()
                    data = resp.json()
                    items = [
                        {
                            "title": art.get("title", ""),
                            "url": art.get("url", ""),
                            "excerpt": f"Coverage indexed via GDELT from {art.get('domain', 'publisher')}.",
                            "published_at": datetime.now(timezone.utc).replace(tzinfo=None),
                        }
                        for art in (data.get("articles") or [])
                    ]
                    stats = ingest_articles_batch(db, src, items)
                    total_inserted += stats["inserted"]
                    total_skipped += stats["skipped"]
                    results.append({"source": src.slug, "status": "ok", **stats})
            except Exception as exc:
                logger.warning("Ingestion failed for %s: %s", src.slug, exc)
                results.append({"source": src.slug, "status": "error", "error": str(exc)[:140]})

    return {
        "total_inserted": total_inserted,
        "total_skipped": total_skipped,
        "sources": results,
    }
