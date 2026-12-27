# Cross-Module Integration Guide (Members 1, 3, and 4)

## Member 1 (Core Shell)
- Load ES module from: `http://localhost:8001/frontend/module.js`
- Load CSS from: `http://localhost:8001/frontend/module.css` (all classes prefixed `sm-ai-`)
- Mount routes `/news`, `/news/:id`, `/impact/:articleId`, `/chat`, `/scam-detector` with `mount(container, context)` and call `unmount()` before route swaps.
- Mount the floating Ask SmartMoney panel using `mountChat(container, context, payload)` and invoke the returned cleanup function on close.
- Provide `context.apiBase = { core, ai, market, learning }`, `context.apiFetch`, `context.navigate`, `context.notify`, `context.openChat`, `context.onLanguageChange`.
- Member 2 validates every protected token via `GET /api/v1/core/auth/me` and fetches profile context via `GET /api/v1/core/profile`.

## Member 3 (Market Intelligence)
- Member 2 calls `GET /api/v1/market/stocks/{symbol}` when a user asks Ask SmartMoney about a listed stock (never invents quotes if Member 3 is offline).
- Member 3 calls `POST /api/v1/ai/explain/company`, `/explain/market`, and `/explain/portfolio` with `{ language, evidence }` and receives `{ summary, observations, possible_factors, uncertainties, sources }`.
- Member 3 may fetch company news via `GET /api/v1/ai/news/company/{symbol}`.

## Member 4 (Learning & Calculators)
- Member 4 reads verified article facts from `GET /api/v1/ai/news/{id}/facts`.
- Member 4 may optionally request question phrasing via `POST /api/v1/ai/quiz/wording` with `{ topic, language, approved_facts, difficulty }`. Member 4 owns quiz creation, validation, and scoring.
- Member 2 proxies calculator requests directly to Member 4 `POST /api/v1/learning/calculate/{emi|expense-impact|inflation|budget}` and glossary lookups to `GET /api/v1/learning/glossary/{term}`.
