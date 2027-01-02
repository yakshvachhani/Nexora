"""Idempotent database seeder for Member 2 demo scenarios, categories, sources, and scam rules."""

from __future__ import annotations

import logging
from datetime import datetime, timezone

from sqlalchemy.orm import Session

from backend.database import sync_postgres_sequences
from backend.models.ai_models import (
    Article,
    ArticleEntity,
    ArticleTopic,
    Category,
    NewsCluster,
    NewsSource,
    ScamRule,
)
from backend.utils.constants import normalize_topic
from backend.utils.demo_data import (
    DEMO_CATEGORIES,
    DEMO_SCAM_RULES,
    DEMO_SOURCES,
    get_demo_articles,
)
from backend.utils.security import canonical_url_hash

logger = logging.getLogger(__name__)


def seed_demo_data(db: Session) -> dict:
    """Seed reference categories, news sources, scam rules, and 21 labeled demo articles."""
    created = {"sources": 0, "categories": 0, "articles": 0, "scam_rules": 0}

    # Sources
    source_map: dict[str, NewsSource] = {}
    for src in DEMO_SOURCES:
        existing = db.query(NewsSource).filter(NewsSource.slug == src["slug"]).first()
        if not existing:
            existing = NewsSource(**src)
            db.add(existing)
            db.flush()
            created["sources"] += 1
        source_map[src["slug"]] = existing

    # Categories
    for cat in DEMO_CATEGORIES:
        existing = db.query(Category).filter(Category.slug == cat["slug"]).first()
        if not existing:
            db.add(Category(**cat))
            created["categories"] += 1

    # Scam Rules
    for rule in DEMO_SCAM_RULES:
        existing = db.query(ScamRule).filter(ScamRule.rule_code == rule["rule_code"]).first()
        if not existing:
            db.add(ScamRule(**rule))
            created["scam_rules"] += 1

    # Seed only non-fictional articles if explicitly supplied (never Article 123 or example.invalid)
    for item in get_demo_articles():
        canonical_url = str(item.get("canonical_url") or "")
        if item.get("id") == 123 or "example.invalid" in canonical_url.lower() or item.get("source_slug") == "smartmoney_demo_wire":
            continue
        url_hash = canonical_url_hash(canonical_url)
        existing = db.query(Article).filter(
            (Article.id == item["id"]) | (Article.canonical_url_hash == url_hash)
        ).first()
        if existing:
            continue

        # Cluster
        cluster_key = item["cluster_key"]
        cluster = db.query(NewsCluster).filter(NewsCluster.cluster_key == cluster_key).first()
        if not cluster:
            cluster = NewsCluster(
                cluster_key=cluster_key,
                canonical_title=item["title"],
                primary_topic=normalize_topic(item["primary_topic"]),
                summary_short=item["excerpt"][:480],
                article_count=1,
                first_seen_at=item["published_at"],
                last_seen_at=item["published_at"],
            )
            db.add(cluster)
            db.flush()
        else:
            cluster.article_count += 1
            if item["published_at"] > cluster.last_seen_at:
                cluster.last_seen_at = item["published_at"]

        src_obj = source_map.get(item["source_slug"])
        article = Article(
            id=item["id"],
            canonical_url_hash=url_hash,
            source_id=src_obj.id if src_obj else None,
            cluster_id=cluster.id,
            category_slug=item["category_slug"],
            primary_topic=normalize_topic(item["primary_topic"]),
            title=item["title"],
            title_hi=item.get("title_hi"),
            title_gu=item.get("title_gu"),
            excerpt=item["excerpt"],
            excerpt_hi=item.get("excerpt_hi"),
            excerpt_gu=item.get("excerpt_gu"),
            canonical_url=item["canonical_url"],
            author=item.get("author"),
            language="en",
            reading_time_minutes=item.get("reading_time_minutes", 3),
            trending_score=item.get("trending_score", 50.0),
            is_featured=item.get("is_featured", False),
            is_demo=True,
            version=1,
            moderation_status="approved",
            verified_facts_json=item.get("verified_facts_json", []),
            key_numbers_json=item.get("key_numbers_json", []),
            definitions_json=item.get("definitions_json", []),
            published_at=item["published_at"],
            ingested_at=datetime.now(timezone.utc).replace(tzinfo=None),
        )
        db.add(article)
        db.flush()

        for topic in set(normalize_topic(t) for t in item.get("topics", [item["primary_topic"]])):
            db.add(ArticleTopic(article_id=article.id, topic_slug=topic))

        for etype, evalue in item.get("entities", []):
            db.add(
                ArticleEntity(
                    article_id=article.id,
                    entity_type=etype,
                    entity_value=evalue,
                    normalized_value=evalue.strip().lower(),
                )
            )
        created["articles"] += 1

    db.commit()
    try:
        sync_postgres_sequences(db.get_bind())
    except Exception as exc:
        logger.debug("PostgreSQL sequence sync skipped/not needed: %s", exc)
    logger.info("Member 2 demo seeding complete: %s", created)
    return created
