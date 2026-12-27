# Member 2 Database Documentation (`ai_*`)

All tables live inside the shared MySQL 8 database `smartmoney` using `utf8mb4` encoding.
Member 2 strictly owns ONLY tables prefixed with `ai_` and never queries or modifies `core_`, `market_`, or `learn_` tables directly.

## Owned Tables (17)

1. `ai_news_sources` — Permitted feeds, official sources (RBI/SEBI/PIB), GDELT, and clearly marked demo sources.
2. `ai_categories` — Localized news category taxonomy (`en`, `hi`, `gu`).
3. `ai_news_clusters` — Event clustering across multiple publishers covering the same story.
4. `ai_articles` — Deduplicated news records with canonical URL hash, provenance, localized demo titles/excerpts, verified facts, key numbers, and definitions.
5. `ai_article_topics` — Normalized shared topic mappings (`interest_rates`, `inflation`, `banking`, etc.).
6. `ai_article_entities` — Extracted companies, stock symbols, sectors, regulators, indicators, and cities (e.g., Surat).
7. `ai_explanations` — Versioned, language- & difficulty-keyed structured explanations (`beginner`, `intermediate`, `advanced`, `eli15`).
8. `ai_personalized_impacts` — User-scoped personalized impact analyses.
9. `ai_bookmarks` — User-scoped article bookmarks with unique `(user_id, article_id)`.
10. `ai_chat_sessions` — User-scoped Ask SmartMoney conversation threads (opt-in history).
11. `ai_chat_messages` — Individual chat messages with source citations JSON.
12. `ai_saved_answers` — User-saved helpful chat responses.
13. `ai_scam_rules` — Configurable local regex rules for financial scam detection (NO raw user messages are stored anywhere).
14. `ai_usage_logs` — AI gateway latency, token counts, provider, and fallback/error telemetry.
15. `ai_source_reviews` — Staff moderation review history for news sources.
16. `ai_cache` — TTL-based AI response cache keyed by language, article version, and difficulty.
17. `ai_content_reports` — User-submitted factual/content reports for staff triage.

## Setup Instructions

```bash
mysql -u smartmoney_user -p smartmoney < database/schema.sql
```

Demo data (20+ fictional offline scenarios including Article 123 and default scam rules) is idempotently seeded on backend startup when `DEMO_MODE=true`, or by running `python -m backend.utils.seed_runner` from `member2-ai/`.
