-- Idempotent PostgreSQL / Supabase migration for member2-ai (auto-verified against SQLAlchemy ORM)
-- Safe to run multiple times: uses IF NOT EXISTS and preserves existing data.

CREATE TABLE IF NOT EXISTS ai_cache (
	id SERIAL NOT NULL, 
	cache_key VARCHAR(64) NOT NULL, 
	namespace VARCHAR(64) NOT NULL, 
	payload_json JSON NOT NULL, 
	expires_at TIMESTAMP WITHOUT TIME ZONE NOT NULL, 
	created_at TIMESTAMP WITHOUT TIME ZONE NOT NULL, 
	PRIMARY KEY (id), 
	UNIQUE (cache_key)
);

CREATE INDEX IF NOT EXISTS ix_ai_cache_expires_at ON ai_cache (expires_at);

CREATE TABLE IF NOT EXISTS ai_categories (
	id SERIAL NOT NULL, 
	slug VARCHAR(64) NOT NULL, 
	name_en VARCHAR(100) NOT NULL, 
	name_hi VARCHAR(120) NOT NULL, 
	name_gu VARCHAR(120) NOT NULL, 
	description VARCHAR(255), 
	is_active BOOLEAN NOT NULL, 
	created_at TIMESTAMP WITHOUT TIME ZONE NOT NULL, 
	PRIMARY KEY (id), 
	UNIQUE (slug)
);

CREATE TABLE IF NOT EXISTS ai_chat_sessions (
	id SERIAL NOT NULL, 
	user_id INTEGER NOT NULL, 
	title VARCHAR(200) NOT NULL, 
	context_type VARCHAR(32), 
	context_id VARCHAR(64), 
	language VARCHAR(8) NOT NULL, 
	history_opt_in BOOLEAN NOT NULL, 
	created_at TIMESTAMP WITHOUT TIME ZONE NOT NULL, 
	updated_at TIMESTAMP WITHOUT TIME ZONE NOT NULL, 
	PRIMARY KEY (id)
);

CREATE INDEX IF NOT EXISTS ix_ai_chat_sessions_user_id ON ai_chat_sessions (user_id);

CREATE TABLE IF NOT EXISTS ai_news_clusters (
	id SERIAL NOT NULL, 
	cluster_key VARCHAR(128) NOT NULL, 
	canonical_title VARCHAR(320) NOT NULL, 
	primary_topic VARCHAR(64) NOT NULL, 
	summary_short VARCHAR(500), 
	article_count INTEGER NOT NULL, 
	first_seen_at TIMESTAMP WITHOUT TIME ZONE NOT NULL, 
	last_seen_at TIMESTAMP WITHOUT TIME ZONE NOT NULL, 
	created_at TIMESTAMP WITHOUT TIME ZONE NOT NULL, 
	PRIMARY KEY (id), 
	UNIQUE (cluster_key)
);

CREATE TABLE IF NOT EXISTS ai_news_sources (
	id SERIAL NOT NULL, 
	slug VARCHAR(64) NOT NULL, 
	name VARCHAR(160) NOT NULL, 
	source_type VARCHAR(32) NOT NULL, 
	base_url VARCHAR(512), 
	feed_url VARCHAR(512), 
	license_note VARCHAR(255), 
	trust_tier VARCHAR(32) NOT NULL, 
	is_active BOOLEAN NOT NULL, 
	last_fetched_at TIMESTAMP WITHOUT TIME ZONE, 
	created_at TIMESTAMP WITHOUT TIME ZONE NOT NULL, 
	updated_at TIMESTAMP WITHOUT TIME ZONE NOT NULL, 
	PRIMARY KEY (id), 
	UNIQUE (slug)
);

CREATE TABLE IF NOT EXISTS ai_scam_rules (
	id SERIAL NOT NULL, 
	rule_code VARCHAR(64) NOT NULL, 
	title VARCHAR(140) NOT NULL, 
	category VARCHAR(48) NOT NULL, 
	pattern_regex VARCHAR(400) NOT NULL, 
	severity VARCHAR(16) NOT NULL, 
	score_weight INTEGER NOT NULL, 
	explanation_en VARCHAR(400) NOT NULL, 
	explanation_hi VARCHAR(450), 
	explanation_gu VARCHAR(450), 
	is_active BOOLEAN NOT NULL, 
	created_at TIMESTAMP WITHOUT TIME ZONE NOT NULL, 
	PRIMARY KEY (id), 
	UNIQUE (rule_code)
);

CREATE TABLE IF NOT EXISTS ai_usage_logs (
	id SERIAL NOT NULL, 
	user_id INTEGER, 
	provider VARCHAR(32) NOT NULL, 
	model_name VARCHAR(64), 
	feature VARCHAR(64) NOT NULL, 
	language VARCHAR(8) NOT NULL, 
	prompt_tokens INTEGER NOT NULL, 
	completion_tokens INTEGER NOT NULL, 
	latency_ms INTEGER NOT NULL, 
	status VARCHAR(24) NOT NULL, 
	error_code VARCHAR(64), 
	created_at TIMESTAMP WITHOUT TIME ZONE NOT NULL, 
	PRIMARY KEY (id)
);

CREATE TABLE IF NOT EXISTS ai_articles (
	id SERIAL NOT NULL, 
	canonical_url_hash VARCHAR(64) NOT NULL, 
	source_id INTEGER, 
	cluster_id INTEGER, 
	category_slug VARCHAR(64) NOT NULL, 
	primary_topic VARCHAR(64) NOT NULL, 
	title VARCHAR(360) NOT NULL, 
	title_hi VARCHAR(420), 
	title_gu VARCHAR(420), 
	excerpt TEXT NOT NULL, 
	excerpt_hi TEXT, 
	excerpt_gu TEXT, 
	canonical_url VARCHAR(700) NOT NULL, 
	image_url VARCHAR(700), 
	author VARCHAR(160), 
	language VARCHAR(8) NOT NULL, 
	reading_time_minutes INTEGER NOT NULL, 
	trending_score NUMERIC(6, 2) NOT NULL, 
	is_featured BOOLEAN NOT NULL, 
	is_demo BOOLEAN NOT NULL, 
	version INTEGER NOT NULL, 
	moderation_status VARCHAR(24) NOT NULL, 
	verified_facts_json JSON, 
	key_numbers_json JSON, 
	definitions_json JSON, 
	published_at TIMESTAMP WITHOUT TIME ZONE NOT NULL, 
	ingested_at TIMESTAMP WITHOUT TIME ZONE NOT NULL, 
	updated_at TIMESTAMP WITHOUT TIME ZONE NOT NULL, 
	PRIMARY KEY (id), 
	UNIQUE (canonical_url_hash), 
	FOREIGN KEY(source_id) REFERENCES ai_news_sources (id) ON DELETE SET NULL, 
	FOREIGN KEY(cluster_id) REFERENCES ai_news_clusters (id) ON DELETE SET NULL
);

CREATE INDEX IF NOT EXISTS idx_ai_articles_cat_pub ON ai_articles (category_slug, published_at);

CREATE INDEX IF NOT EXISTS idx_ai_articles_topic_pub ON ai_articles (primary_topic, published_at);

CREATE INDEX IF NOT EXISTS idx_ai_articles_trending ON ai_articles (trending_score, published_at);

CREATE TABLE IF NOT EXISTS ai_chat_messages (
	id SERIAL NOT NULL, 
	session_id INTEGER NOT NULL, 
	user_id INTEGER NOT NULL, 
	role VARCHAR(16) NOT NULL, 
	content TEXT NOT NULL, 
	sources_json JSON, 
	language VARCHAR(8) NOT NULL, 
	provider VARCHAR(32), 
	created_at TIMESTAMP WITHOUT TIME ZONE NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(session_id) REFERENCES ai_chat_sessions (id) ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS ix_ai_chat_messages_session_id ON ai_chat_messages (session_id);

CREATE TABLE IF NOT EXISTS ai_source_reviews (
	id SERIAL NOT NULL, 
	source_id INTEGER NOT NULL, 
	reviewer_user_id INTEGER NOT NULL, 
	decision VARCHAR(24) NOT NULL, 
	notes VARCHAR(500), 
	reviewed_at TIMESTAMP WITHOUT TIME ZONE NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(source_id) REFERENCES ai_news_sources (id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS ai_article_entities (
	id SERIAL NOT NULL, 
	article_id INTEGER NOT NULL, 
	entity_type VARCHAR(32) NOT NULL, 
	entity_value VARCHAR(160) NOT NULL, 
	normalized_value VARCHAR(160) NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(article_id) REFERENCES ai_articles (id) ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS idx_ai_entities_lookup ON ai_article_entities (entity_type, normalized_value);

CREATE TABLE IF NOT EXISTS ai_article_topics (
	id SERIAL NOT NULL, 
	article_id INTEGER NOT NULL, 
	topic_slug VARCHAR(64) NOT NULL, 
	relevance_weight NUMERIC(5, 2) NOT NULL, 
	PRIMARY KEY (id), 
	CONSTRAINT uq_ai_article_topic UNIQUE (article_id, topic_slug), 
	FOREIGN KEY(article_id) REFERENCES ai_articles (id) ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS ix_ai_article_topics_topic_slug ON ai_article_topics (topic_slug);

CREATE TABLE IF NOT EXISTS ai_bookmarks (
	id SERIAL NOT NULL, 
	user_id INTEGER NOT NULL, 
	article_id INTEGER NOT NULL, 
	note VARCHAR(255), 
	created_at TIMESTAMP WITHOUT TIME ZONE NOT NULL, 
	PRIMARY KEY (id), 
	CONSTRAINT uq_ai_bookmark_user_article UNIQUE (user_id, article_id), 
	FOREIGN KEY(article_id) REFERENCES ai_articles (id) ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS ix_ai_bookmarks_user_id ON ai_bookmarks (user_id);

CREATE TABLE IF NOT EXISTS ai_content_reports (
	id SERIAL NOT NULL, 
	article_id INTEGER NOT NULL, 
	reporter_user_id INTEGER NOT NULL, 
	reason VARCHAR(120) NOT NULL, 
	details VARCHAR(500), 
	status VARCHAR(24) NOT NULL, 
	admin_note VARCHAR(400), 
	created_at TIMESTAMP WITHOUT TIME ZONE NOT NULL, 
	updated_at TIMESTAMP WITHOUT TIME ZONE NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(article_id) REFERENCES ai_articles (id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS ai_explanations (
	id SERIAL NOT NULL, 
	article_id INTEGER NOT NULL, 
	article_version INTEGER NOT NULL, 
	language VARCHAR(8) NOT NULL, 
	difficulty VARCHAR(24) NOT NULL, 
	payload_json JSON NOT NULL, 
	provider VARCHAR(32) NOT NULL, 
	model_name VARCHAR(64), 
	is_fallback BOOLEAN NOT NULL, 
	review_status VARCHAR(24) NOT NULL, 
	created_at TIMESTAMP WITHOUT TIME ZONE NOT NULL, 
	updated_at TIMESTAMP WITHOUT TIME ZONE NOT NULL, 
	PRIMARY KEY (id), 
	CONSTRAINT uq_ai_explanation_key UNIQUE (article_id, article_version, language, difficulty), 
	FOREIGN KEY(article_id) REFERENCES ai_articles (id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS ai_personalized_impacts (
	id SERIAL NOT NULL, 
	article_id INTEGER NOT NULL, 
	user_id INTEGER NOT NULL, 
	language VARCHAR(8) NOT NULL, 
	perspective VARCHAR(64) NOT NULL, 
	relevance_label VARCHAR(16) NOT NULL, 
	matched_factors_json JSON, 
	payload_json JSON NOT NULL, 
	created_at TIMESTAMP WITHOUT TIME ZONE NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(article_id) REFERENCES ai_articles (id) ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS idx_ai_impacts_user_article ON ai_personalized_impacts (user_id, article_id);

CREATE TABLE IF NOT EXISTS ai_saved_answers (
	id SERIAL NOT NULL, 
	user_id INTEGER NOT NULL, 
	message_id INTEGER, 
	question VARCHAR(500) NOT NULL, 
	answer TEXT NOT NULL, 
	sources_json JSON, 
	language VARCHAR(8) NOT NULL, 
	created_at TIMESTAMP WITHOUT TIME ZONE NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(message_id) REFERENCES ai_chat_messages (id) ON DELETE SET NULL
);

CREATE INDEX IF NOT EXISTS ix_ai_saved_answers_user_id ON ai_saved_answers (user_id);
