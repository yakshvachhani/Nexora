# Member 2 API Contract (`/api/v1/ai`)

Base URL: `http://localhost:8001/api/v1/ai` (health: `GET http://localhost:8001/health`).
Every endpoint uses the common SmartMoney envelope: `{ "success": true, "data": ..., "message": ..., "meta": ... }`.

## Public / Authenticated Endpoints

| Method | Path | Purpose | Auth |
| --- | --- | --- | --- |
| `GET` | `/health` | Service status, DB driver, AI provider configuration | Public |
| `GET` | `/dashboard?language=en` | `{ briefing, trending_news, recommended_news }` | Optional |
| `GET` | `/briefing?language=en` | Daily financial briefing | Public |
| `GET` | `/categories` | Localized news categories (`en`, `hi`, `gu`) | Public |
| `GET` | `/news` | Paginated feed (`search`, `category`, `topic`, `source`, `date_from`, `sort`, `demo_only`) | Optional |
| `GET` | `/news/company/{symbol}` | News linked to a company/symbol (e.g., `RELIANCE.NS`) | Optional |
| `GET` | `/news/{id}` | Article detail + localized title/excerpt + facts | Optional |
| `GET` | `/news/{id}/explanation` | Structured explainer (`difficulty=beginner|intermediate|advanced|eli15`, `language`) | Optional |
| `GET` | `/news/{id}/impact` | Personalized impact, perspectives, Surat impact, calculator link | Optional |
| `GET` | `/news/{id}/facts` | Verified facts contract for Member 4 quizzes | Public |
| `GET` | `/news/{id}/related` | Same-event cluster & related-topic stories | Optional |
| `POST` | `/news/refresh` | Manual RSS/GDELT ingestion cycle | Staff/Admin |
| `POST` | `/news/report` | Report factual/content issue | Bearer |
| `GET` / `POST` / `DELETE` | `/bookmarks`, `/bookmarks/{id}` | User-scoped article bookmarks | Bearer |
| `POST` | `/chat` | Ask SmartMoney contextual Q&A (opt-in history) | Bearer |
| `GET` | `/chat/history` | List user's own chat threads | Bearer |
| `GET` / `DELETE` | `/chat/sessions/{id}` | Read or delete own thread (404 cross-user) | Bearer |
| `GET` / `POST` / `DELETE` | `/chat/saved`, `/chat/saved/{id}` | User-saved chat answers | Bearer |
| `POST` | `/scam/check` | Local rule + redaction scam detector (never stores raw text / never opens URLs) | Optional |
| `POST` | `/explain/company` | `{ language, evidence }` → `{ summary, observations, possible_factors, uncertainties, sources }` | Optional |
| `POST` | `/explain/market` | Same evidence explainer contract | Optional |
| `POST` | `/explain/portfolio` | Same evidence explainer contract | Optional |
| `POST` | `/quiz/wording` | Optional AI wording ONLY for Member 4 approved facts | Optional |
| `POST` | `/impact/calculate` | Proxies to Member 4 `/api/v1/learning/calculate/{type}` | Optional |
| `GET` | `/glossary/{term}` | Proxies to Member 4 `/api/v1/learning/glossary/{term}` | Public |

## Staff-Only Admin Endpoints (`/api/v1/ai/admin/*`)

All require verified `admin` / `staff` / `moderator` role from Member 1 `GET /api/v1/core/auth/me`:
- `GET /admin/news`, `PATCH /admin/news/{article_id}`
- `POST /admin/categories`
- `GET /admin/explanations`, `PATCH /admin/explanations/{id}/review`
- `GET /admin/reports`, `PATCH /admin/reports/{id}`
- `POST /admin/sources/review`
- `GET /admin/usage`
- `GET /admin/scam-rules`, `POST /admin/scam-rules`
