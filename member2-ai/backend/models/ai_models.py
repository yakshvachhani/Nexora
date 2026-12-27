"""SQLAlchemy 2.0 ORM models for all 17 Member 2 `ai_*` tables."""

from __future__ import annotations

from datetime import datetime, timezone
from decimal import Decimal
from typing import Any, List, Optional

from sqlalchemy import (
    JSON,
    Boolean,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from backend.database import Base


def utcnow() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


class NewsSource(Base):
    __tablename__ = "ai_news_sources"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    slug: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    source_type: Mapped[str] = mapped_column(String(32), default="rss", nullable=False)
    base_url: Mapped[Optional[str]] = mapped_column(String(512), nullable=True)
    feed_url: Mapped[Optional[str]] = mapped_column(String(512), nullable=True)
    license_note: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    trust_tier: Mapped[str] = mapped_column(String(32), default="major_publication", nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    last_fetched_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, onupdate=utcnow, nullable=False)

    articles: Mapped[List["Article"]] = relationship(back_populates="source")


class Category(Base):
    __tablename__ = "ai_categories"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    slug: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)
    name_en: Mapped[str] = mapped_column(String(100), nullable=False)
    name_hi: Mapped[str] = mapped_column(String(120), nullable=False)
    name_gu: Mapped[str] = mapped_column(String(120), nullable=False)
    description: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, nullable=False)


class NewsCluster(Base):
    __tablename__ = "ai_news_clusters"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    cluster_key: Mapped[str] = mapped_column(String(128), unique=True, nullable=False)
    canonical_title: Mapped[str] = mapped_column(String(320), nullable=False)
    primary_topic: Mapped[str] = mapped_column(String(64), nullable=False)
    summary_short: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    article_count: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    first_seen_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, nullable=False)
    last_seen_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, nullable=False)


class Article(Base):
    __tablename__ = "ai_articles"
    __table_args__ = (
        Index("idx_ai_articles_topic_pub", "primary_topic", "published_at"),
        Index("idx_ai_articles_cat_pub", "category_slug", "published_at"),
        Index("idx_ai_articles_trending", "trending_score", "published_at"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    canonical_url_hash: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)
    source_id: Mapped[Optional[int]] = mapped_column(ForeignKey("ai_news_sources.id", ondelete="SET NULL"), nullable=True)
    cluster_id: Mapped[Optional[int]] = mapped_column(ForeignKey("ai_news_clusters.id", ondelete="SET NULL"), nullable=True)
    category_slug: Mapped[str] = mapped_column(String(64), nullable=False)
    primary_topic: Mapped[str] = mapped_column(String(64), nullable=False)
    title: Mapped[str] = mapped_column(String(360), nullable=False)
    title_hi: Mapped[Optional[str]] = mapped_column(String(420), nullable=True)
    title_gu: Mapped[Optional[str]] = mapped_column(String(420), nullable=True)
    excerpt: Mapped[str] = mapped_column(Text, nullable=False)
    excerpt_hi: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    excerpt_gu: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    canonical_url: Mapped[str] = mapped_column(String(700), nullable=False)
    image_url: Mapped[Optional[str]] = mapped_column(String(700), nullable=True)
    author: Mapped[Optional[str]] = mapped_column(String(160), nullable=True)
    language: Mapped[str] = mapped_column(String(8), default="en", nullable=False)
    reading_time_minutes: Mapped[int] = mapped_column(Integer, default=3, nullable=False)
    trending_score: Mapped[Decimal] = mapped_column(Numeric(6, 2), default=Decimal("0.00"), nullable=False)
    is_featured: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    is_demo: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    version: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    moderation_status: Mapped[str] = mapped_column(String(24), default="approved", nullable=False)
    verified_facts_json: Mapped[Optional[Any]] = mapped_column(JSON, nullable=True)
    key_numbers_json: Mapped[Optional[Any]] = mapped_column(JSON, nullable=True)
    definitions_json: Mapped[Optional[Any]] = mapped_column(JSON, nullable=True)
    published_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    ingested_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, onupdate=utcnow, nullable=False)

    source: Mapped[Optional[NewsSource]] = relationship(back_populates="articles")
    topics: Mapped[List["ArticleTopic"]] = relationship(back_populates="article", cascade="all, delete-orphan")
    entities: Mapped[List["ArticleEntity"]] = relationship(back_populates="article", cascade="all, delete-orphan")


class ArticleTopic(Base):
    __tablename__ = "ai_article_topics"
    __table_args__ = (UniqueConstraint("article_id", "topic_slug", name="uq_ai_article_topic"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    article_id: Mapped[int] = mapped_column(ForeignKey("ai_articles.id", ondelete="CASCADE"), nullable=False)
    topic_slug: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    relevance_weight: Mapped[Decimal] = mapped_column(Numeric(5, 2), default=Decimal("1.00"), nullable=False)

    article: Mapped[Article] = relationship(back_populates="topics")


class ArticleEntity(Base):
    __tablename__ = "ai_article_entities"
    __table_args__ = (Index("idx_ai_entities_lookup", "entity_type", "normalized_value"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    article_id: Mapped[int] = mapped_column(ForeignKey("ai_articles.id", ondelete="CASCADE"), nullable=False)
    entity_type: Mapped[str] = mapped_column(String(32), nullable=False)
    entity_value: Mapped[str] = mapped_column(String(160), nullable=False)
    normalized_value: Mapped[str] = mapped_column(String(160), nullable=False)

    article: Mapped[Article] = relationship(back_populates="entities")


class Explanation(Base):
    __tablename__ = "ai_explanations"
    __table_args__ = (
        UniqueConstraint("article_id", "article_version", "language", "difficulty", name="uq_ai_explanation_key"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    article_id: Mapped[int] = mapped_column(ForeignKey("ai_articles.id", ondelete="CASCADE"), nullable=False)
    article_version: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    language: Mapped[str] = mapped_column(String(8), default="en", nullable=False)
    difficulty: Mapped[str] = mapped_column(String(24), default="beginner", nullable=False)
    payload_json: Mapped[Any] = mapped_column(JSON, nullable=False)
    provider: Mapped[str] = mapped_column(String(32), default="template", nullable=False)
    model_name: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    is_fallback: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    review_status: Mapped[str] = mapped_column(String(24), default="unreviewed", nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, onupdate=utcnow, nullable=False)


class PersonalizedImpact(Base):
    __tablename__ = "ai_personalized_impacts"
    __table_args__ = (Index("idx_ai_impacts_user_article", "user_id", "article_id"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    article_id: Mapped[int] = mapped_column(ForeignKey("ai_articles.id", ondelete="CASCADE"), nullable=False)
    user_id: Mapped[int] = mapped_column(Integer, nullable=False)
    language: Mapped[str] = mapped_column(String(8), default="en", nullable=False)
    perspective: Mapped[str] = mapped_column(String(64), default="profile", nullable=False)
    relevance_label: Mapped[str] = mapped_column(String(16), default="Medium", nullable=False)
    matched_factors_json: Mapped[Optional[Any]] = mapped_column(JSON, nullable=True)
    payload_json: Mapped[Any] = mapped_column(JSON, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, nullable=False)


class Bookmark(Base):
    __tablename__ = "ai_bookmarks"
    __table_args__ = (UniqueConstraint("user_id", "article_id", name="uq_ai_bookmark_user_article"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(Integer, nullable=False, index=True)
    article_id: Mapped[int] = mapped_column(ForeignKey("ai_articles.id", ondelete="CASCADE"), nullable=False)
    note: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, nullable=False)


class ChatSession(Base):
    __tablename__ = "ai_chat_sessions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(Integer, nullable=False, index=True)
    title: Mapped[str] = mapped_column(String(200), default="New SmartMoney Chat", nullable=False)
    context_type: Mapped[Optional[str]] = mapped_column(String(32), nullable=True)
    context_id: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    language: Mapped[str] = mapped_column(String(8), default="en", nullable=False)
    history_opt_in: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, onupdate=utcnow, nullable=False)

    messages: Mapped[List["ChatMessage"]] = relationship(back_populates="session", cascade="all, delete-orphan")


class ChatMessage(Base):
    __tablename__ = "ai_chat_messages"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    session_id: Mapped[int] = mapped_column(ForeignKey("ai_chat_sessions.id", ondelete="CASCADE"), nullable=False, index=True)
    user_id: Mapped[int] = mapped_column(Integer, nullable=False)
    role: Mapped[str] = mapped_column(String(16), nullable=False)
    content: Mapped[str] = mapped_column(Text, nullable=False)
    sources_json: Mapped[Optional[Any]] = mapped_column(JSON, nullable=True)
    language: Mapped[str] = mapped_column(String(8), default="en", nullable=False)
    provider: Mapped[Optional[str]] = mapped_column(String(32), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, nullable=False)

    session: Mapped[ChatSession] = relationship(back_populates="messages")


class SavedAnswer(Base):
    __tablename__ = "ai_saved_answers"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(Integer, nullable=False, index=True)
    message_id: Mapped[Optional[int]] = mapped_column(ForeignKey("ai_chat_messages.id", ondelete="SET NULL"), nullable=True)
    question: Mapped[str] = mapped_column(String(500), nullable=False)
    answer: Mapped[str] = mapped_column(Text, nullable=False)
    sources_json: Mapped[Optional[Any]] = mapped_column(JSON, nullable=True)
    language: Mapped[str] = mapped_column(String(8), default="en", nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, nullable=False)


class ScamRule(Base):
    __tablename__ = "ai_scam_rules"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    rule_code: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)
    title: Mapped[str] = mapped_column(String(140), nullable=False)
    category: Mapped[str] = mapped_column(String(48), nullable=False)
    pattern_regex: Mapped[str] = mapped_column(String(400), nullable=False)
    severity: Mapped[str] = mapped_column(String(16), default="medium", nullable=False)
    score_weight: Mapped[int] = mapped_column(Integer, default=15, nullable=False)
    explanation_en: Mapped[str] = mapped_column(String(400), nullable=False)
    explanation_hi: Mapped[Optional[str]] = mapped_column(String(450), nullable=True)
    explanation_gu: Mapped[Optional[str]] = mapped_column(String(450), nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, nullable=False)


class UsageLog(Base):
    __tablename__ = "ai_usage_logs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    provider: Mapped[str] = mapped_column(String(32), nullable=False)
    model_name: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    feature: Mapped[str] = mapped_column(String(64), nullable=False)
    language: Mapped[str] = mapped_column(String(8), default="en", nullable=False)
    prompt_tokens: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    completion_tokens: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    latency_ms: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    status: Mapped[str] = mapped_column(String(24), default="ok", nullable=False)
    error_code: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, nullable=False)


class SourceReview(Base):
    __tablename__ = "ai_source_reviews"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    source_id: Mapped[int] = mapped_column(ForeignKey("ai_news_sources.id", ondelete="CASCADE"), nullable=False)
    reviewer_user_id: Mapped[int] = mapped_column(Integer, nullable=False)
    decision: Mapped[str] = mapped_column(String(24), nullable=False)
    notes: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    reviewed_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, nullable=False)


class AICache(Base):
    __tablename__ = "ai_cache"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    cache_key: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)
    namespace: Mapped[str] = mapped_column(String(64), nullable=False)
    payload_json: Mapped[Any] = mapped_column(JSON, nullable=False)
    expires_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, nullable=False)


class ContentReport(Base):
    __tablename__ = "ai_content_reports"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    article_id: Mapped[int] = mapped_column(ForeignKey("ai_articles.id", ondelete="CASCADE"), nullable=False)
    reporter_user_id: Mapped[int] = mapped_column(Integer, nullable=False)
    reason: Mapped[str] = mapped_column(String(120), nullable=False)
    details: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    status: Mapped[str] = mapped_column(String(24), default="open", nullable=False)
    admin_note: Mapped[Optional[str]] = mapped_column(String(400), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, onupdate=utcnow, nullable=False)
