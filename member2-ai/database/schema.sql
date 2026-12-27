-- =============================================================================
-- SmartMoney — Member 2 (AI & Financial News Intelligence)
-- Database: smartmoney | Engine: MySQL 8 | Charset: utf8mb4
-- STRICT OWNERSHIP: Member 2 owns ONLY ai_* tables.
-- =============================================================================

CREATE DATABASE IF NOT EXISTS smartmoney
    CHARACTER SET utf8mb4
    COLLATE utf8mb4_unicode_ci;

USE smartmoney;

-- 1. ai_news_sources
CREATE TABLE IF NOT EXISTS ai_news_sources (
    id INT AUTO_INCREMENT PRIMARY KEY,
    slug VARCHAR(64) NOT NULL UNIQUE,
    name VARCHAR(160) NOT NULL,
    source_type ENUM('rss', 'gdelt', 'official', 'demo') NOT NULL DEFAULT 'rss',
    base_url VARCHAR(512) NULL,
    feed_url VARCHAR(512) NULL,
    license_note VARCHAR(255) NULL,
    trust_tier ENUM('official', 'major_publication', 'aggregator', 'demo') NOT NULL DEFAULT 'major_publication',
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    last_fetched_at DATETIME NULL,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 2. ai_categories
CREATE TABLE IF NOT EXISTS ai_categories (
    id INT AUTO_INCREMENT PRIMARY KEY,
    slug VARCHAR(64) NOT NULL UNIQUE,
    name_en VARCHAR(100) NOT NULL,
    name_hi VARCHAR(120) NOT NULL,
    name_gu VARCHAR(120) NOT NULL,
    description VARCHAR(255) NULL,
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 3. ai_news_clusters
CREATE TABLE IF NOT EXISTS ai_news_clusters (
    id INT AUTO_INCREMENT PRIMARY KEY,
    cluster_key VARCHAR(128) NOT NULL UNIQUE,
    canonical_title VARCHAR(320) NOT NULL,
    primary_topic VARCHAR(64) NOT NULL,
    summary_short VARCHAR(500) NULL,
    article_count INT NOT NULL DEFAULT 1,
    first_seen_at DATETIME NOT NULL,
    last_seen_at DATETIME NOT NULL,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 4. ai_articles
CREATE TABLE IF NOT EXISTS ai_articles (
    id INT AUTO_INCREMENT PRIMARY KEY,
    canonical_url_hash CHAR(64) NOT NULL UNIQUE,
    source_id INT NULL,
    cluster_id INT NULL,
    category_slug VARCHAR(64) NOT NULL,
    primary_topic VARCHAR(64) NOT NULL,
    title VARCHAR(360) NOT NULL,
    title_hi VARCHAR(420) NULL,
    title_gu VARCHAR(420) NULL,
    excerpt TEXT NOT NULL,
    excerpt_hi TEXT NULL,
    excerpt_gu TEXT NULL,
    canonical_url VARCHAR(700) NOT NULL,
    image_url VARCHAR(700) NULL,
    author VARCHAR(160) NULL,
    language VARCHAR(8) NOT NULL DEFAULT 'en',
    reading_time_minutes INT NOT NULL DEFAULT 3,
    trending_score DECIMAL(6, 2) NOT NULL DEFAULT 0.00,
    is_featured BOOLEAN NOT NULL DEFAULT FALSE,
    is_demo BOOLEAN NOT NULL DEFAULT FALSE,
    version INT NOT NULL DEFAULT 1,
    moderation_status ENUM('approved', 'pending', 'rejected') NOT NULL DEFAULT 'approved',
    verified_facts_json JSON NULL,
    key_numbers_json JSON NULL,
    definitions_json JSON NULL,
    published_at DATETIME NOT NULL,
    ingested_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    INDEX idx_ai_articles_topic_pub (primary_topic, published_at DESC),
    INDEX idx_ai_articles_cat_pub (category_slug, published_at DESC),
    INDEX idx_ai_articles_trending (trending_score DESC, published_at DESC),
    INDEX idx_ai_articles_demo (is_demo, moderation_status),
    CONSTRAINT fk_ai_articles_source FOREIGN KEY (source_id) REFERENCES ai_news_sources(id) ON DELETE SET NULL,
    CONSTRAINT fk_ai_articles_cluster FOREIGN KEY (cluster_id) REFERENCES ai_news_clusters(id) ON DELETE SET NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 5. ai_article_topics
CREATE TABLE IF NOT EXISTS ai_article_topics (
    id INT AUTO_INCREMENT PRIMARY KEY,
    article_id INT NOT NULL,
    topic_slug VARCHAR(64) NOT NULL,
    relevance_weight DECIMAL(5, 2) NOT NULL DEFAULT 1.00,
    UNIQUE KEY uq_ai_article_topic (article_id, topic_slug),
    INDEX idx_ai_article_topics_topic (topic_slug),
    CONSTRAINT fk_ai_article_topics_article FOREIGN KEY (article_id) REFERENCES ai_articles(id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 6. ai_article_entities
CREATE TABLE IF NOT EXISTS ai_article_entities (
    id INT AUTO_INCREMENT PRIMARY KEY,
    article_id INT NOT NULL,
    entity_type ENUM('company', 'symbol', 'sector', 'regulator', 'indicator', 'city', 'keyword') NOT NULL,
    entity_value VARCHAR(160) NOT NULL,
    normalized_value VARCHAR(160) NOT NULL,
    INDEX idx_ai_entities_lookup (entity_type, normalized_value),
    CONSTRAINT fk_ai_entities_article FOREIGN KEY (article_id) REFERENCES ai_articles(id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 7. ai_explanations
CREATE TABLE IF NOT EXISTS ai_explanations (
    id INT AUTO_INCREMENT PRIMARY KEY,
    article_id INT NOT NULL,
    article_version INT NOT NULL DEFAULT 1,
    language VARCHAR(8) NOT NULL DEFAULT 'en',
    difficulty ENUM('beginner', 'intermediate', 'advanced', 'eli15') NOT NULL DEFAULT 'beginner',
    payload_json JSON NOT NULL,
    provider VARCHAR(32) NOT NULL DEFAULT 'template',
    model_name VARCHAR(64) NULL,
    is_fallback BOOLEAN NOT NULL DEFAULT FALSE,
    review_status ENUM('unreviewed', 'approved', 'flagged') NOT NULL DEFAULT 'unreviewed',
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    UNIQUE KEY uq_ai_explanation_key (article_id, article_version, language, difficulty),
    CONSTRAINT fk_ai_explanations_article FOREIGN KEY (article_id) REFERENCES ai_articles(id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 8. ai_personalized_impacts
CREATE TABLE IF NOT EXISTS ai_personalized_impacts (
    id INT AUTO_INCREMENT PRIMARY KEY,
    article_id INT NOT NULL,
    user_id INT NOT NULL,
    language VARCHAR(8) NOT NULL DEFAULT 'en',
    perspective VARCHAR(64) NOT NULL DEFAULT 'profile',
    relevance_label ENUM('High', 'Medium', 'Low') NOT NULL DEFAULT 'Medium',
    matched_factors_json JSON NULL,
    payload_json JSON NOT NULL,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    INDEX idx_ai_impacts_user_article (user_id, article_id),
    CONSTRAINT fk_ai_impacts_article FOREIGN KEY (article_id) REFERENCES ai_articles(id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 9. ai_bookmarks
CREATE TABLE IF NOT EXISTS ai_bookmarks (
    id INT AUTO_INCREMENT PRIMARY KEY,
    user_id INT NOT NULL,
    article_id INT NOT NULL,
    note VARCHAR(255) NULL,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    UNIQUE KEY uq_ai_bookmark_user_article (user_id, article_id),
    INDEX idx_ai_bookmarks_user (user_id, created_at DESC),
    CONSTRAINT fk_ai_bookmarks_article FOREIGN KEY (article_id) REFERENCES ai_articles(id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 10. ai_chat_sessions
CREATE TABLE IF NOT EXISTS ai_chat_sessions (
    id INT AUTO_INCREMENT PRIMARY KEY,
    user_id INT NOT NULL,
    title VARCHAR(200) NOT NULL DEFAULT 'New SmartMoney Chat',
    context_type VARCHAR(32) NULL,
    context_id VARCHAR(64) NULL,
    language VARCHAR(8) NOT NULL DEFAULT 'en',
    history_opt_in BOOLEAN NOT NULL DEFAULT TRUE,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    INDEX idx_ai_chat_sessions_user (user_id, updated_at DESC)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 11. ai_chat_messages
CREATE TABLE IF NOT EXISTS ai_chat_messages (
    id INT AUTO_INCREMENT PRIMARY KEY,
    session_id INT NOT NULL,
    user_id INT NOT NULL,
    role ENUM('user', 'assistant') NOT NULL,
    content TEXT NOT NULL,
    sources_json JSON NULL,
    language VARCHAR(8) NOT NULL DEFAULT 'en',
    provider VARCHAR(32) NULL,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    INDEX idx_ai_chat_messages_session (session_id, created_at ASC),
    CONSTRAINT fk_ai_chat_messages_session FOREIGN KEY (session_id) REFERENCES ai_chat_sessions(id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 12. ai_saved_answers
CREATE TABLE IF NOT EXISTS ai_saved_answers (
    id INT AUTO_INCREMENT PRIMARY KEY,
    user_id INT NOT NULL,
    message_id INT NULL,
    question VARCHAR(500) NOT NULL,
    answer TEXT NOT NULL,
    sources_json JSON NULL,
    language VARCHAR(8) NOT NULL DEFAULT 'en',
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    INDEX idx_ai_saved_answers_user (user_id, created_at DESC),
    CONSTRAINT fk_ai_saved_answers_msg FOREIGN KEY (message_id) REFERENCES ai_chat_messages(id) ON DELETE SET NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 13. ai_scam_rules
CREATE TABLE IF NOT EXISTS ai_scam_rules (
    id INT AUTO_INCREMENT PRIMARY KEY,
    rule_code VARCHAR(64) NOT NULL UNIQUE,
    title VARCHAR(140) NOT NULL,
    category ENUM(
        'promised_returns',
        'unrealistic_claims',
        'credential_request',
        'urgency',
        'advance_payment',
        'suspicious_link',
        'impersonation',
        'false_authority',
        'group_pressure'
    ) NOT NULL,
    pattern_regex VARCHAR(400) NOT NULL,
    severity ENUM('low', 'medium', 'high') NOT NULL DEFAULT 'medium',
    score_weight INT NOT NULL DEFAULT 15,
    explanation_en VARCHAR(400) NOT NULL,
    explanation_hi VARCHAR(450) NULL,
    explanation_gu VARCHAR(450) NULL,
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 14. ai_usage_logs
CREATE TABLE IF NOT EXISTS ai_usage_logs (
    id INT AUTO_INCREMENT PRIMARY KEY,
    user_id INT NULL,
    provider VARCHAR(32) NOT NULL,
    model_name VARCHAR(64) NULL,
    feature VARCHAR(64) NOT NULL,
    language VARCHAR(8) NOT NULL DEFAULT 'en',
    prompt_tokens INT NOT NULL DEFAULT 0,
    completion_tokens INT NOT NULL DEFAULT 0,
    latency_ms INT NOT NULL DEFAULT 0,
    status ENUM('ok', 'fallback', 'error', 'cached') NOT NULL DEFAULT 'ok',
    error_code VARCHAR(64) NULL,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    INDEX idx_ai_usage_created (created_at DESC),
    INDEX idx_ai_usage_feature (feature, status)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 15. ai_source_reviews
CREATE TABLE IF NOT EXISTS ai_source_reviews (
    id INT AUTO_INCREMENT PRIMARY KEY,
    source_id INT NOT NULL,
    reviewer_user_id INT NOT NULL,
    decision ENUM('approved', 'restricted', 'suspended') NOT NULL,
    notes VARCHAR(500) NULL,
    reviewed_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT fk_ai_source_reviews_source FOREIGN KEY (source_id) REFERENCES ai_news_sources(id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 16. ai_cache
CREATE TABLE IF NOT EXISTS ai_cache (
    id INT AUTO_INCREMENT PRIMARY KEY,
    cache_key CHAR(64) NOT NULL UNIQUE,
    namespace VARCHAR(64) NOT NULL,
    payload_json JSON NOT NULL,
    expires_at DATETIME NOT NULL,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    INDEX idx_ai_cache_exp (expires_at)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 17. ai_content_reports
CREATE TABLE IF NOT EXISTS ai_content_reports (
    id INT AUTO_INCREMENT PRIMARY KEY,
    article_id INT NOT NULL,
    reporter_user_id INT NOT NULL,
    reason VARCHAR(120) NOT NULL,
    details VARCHAR(500) NULL,
    status ENUM('open', 'reviewed', 'dismissed', 'resolved') NOT NULL DEFAULT 'open',
    admin_note VARCHAR(400) NULL,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    INDEX idx_ai_reports_status (status, created_at DESC),
    CONSTRAINT fk_ai_reports_article FOREIGN KEY (article_id) REFERENCES ai_articles(id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
