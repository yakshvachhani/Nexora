# Member 3 API Contract (`/api/v1/market`)

Base URL (default): `http://localhost:8002/api/v1/market`  
Health check: `GET http://localhost:8002/health`

## Standard Response Envelopes

Success:
```json
{
  "success": true,
  "data": {},
  "message": "Request successful",
  "meta": {
    "as_of": "2026-12-27T16:30:00Z",
    "source": "SmartMoney Demo Fixture (Simulated)",
    "is_demo": true
  }
}
```

Error:
```json
{
  "success": false,
  "error": {
    "code": "INSUFFICIENT_CASH",
    "message": "Insufficient virtual cash..."
  }
}
```

## Authentication Contract
- Member 1 exclusively owns login/registration and JWT issuance.
- Protected endpoints validate `Authorization: Bearer <token>` by forwarding it to `GET {CORE_API_BASE}/auth/me`.
- Expects `{id, name, roles, language}` inside `data`.
- Explicit dev-only demo tokens work **only** when `DEMO_AUTH_ENABLED=true` and `APP_ENV != production`:
  - `demo-user-token` (id=1, role=`user`)
  - `demo-user-2-token` (id=2, role=`user`)
  - `demo-admin-token` (id=99, roles=`["admin","staff","user"]`)

## Dashboard Contract (`GET /dashboard`)
Auth: Optional (when authenticated, populates `watchlist` and `portfolio`).

```json
{
  "indices": [ { "symbol": "^NSEI", "short_name": "NIFTY 50", "last_price": 23850.0, "percent_change": 0.42 } ],
  "commodities": [ { "symbol": "GC=F", "unit": "USD / troy oz (COMEX, not Indian retail)" } ],
  "currencies": [ { "symbol": "INR=X", "last_price": 84.65 } ],
  "gainers": [],
  "losers": [],
  "sentiment": { "score": 61.5, "label": "Constructive", "formula": "..." },
  "watchlist": [],
  "events": [],
  "portfolio": { "total_value": 100000.0, "cash_balance": 100000.0, "unrealized_pnl": 0.0, "realized_pnl": 0.0, "total_return_pct": 0.0, "positions_count": 0 }
}
```

## Complete Endpoint Reference

### Market Data & Research
| Method | Path | Auth | Description |
|---|---|---|---|
| `GET` | `/dashboard` | Optional | Aggregated Member 1 dashboard summary |
| `GET` | `/overview` | Public | Indian/global indices, commodities, FX, movers, breadth, sentiment, sectors, heatmap |
| `GET` | `/indices` | Public | Indian indices (8), global (4), commodities (3), currencies (3) |
| `GET` | `/gainers` | Public | Top gaining NSE equities (`?limit=10`) |
| `GET` | `/losers` | Public | Top losing NSE equities (`?limit=10`) |
| `GET` | `/sectors` | Public | 8 sector rollups with advances/declines & constituent lists |
| `GET` | `/stocks` | Public | Autocomplete, screening, sorting, pagination, compare (`?symbols=A,B,C,D`, max 4) |
| `GET` | `/stocks/{symbol}` | Public | Company profile, quote, fundamentals, corporate actions, Member 2 news |
| `GET` | `/stocks/{symbol}/history` | Public | OHLCV + `range`, `indicators` (`sma,ema,rsi,macd,bb`), `compare`, `as_of` |
| `GET` | `/stocks/{symbol}/fundamentals` | Public | Ratios + annual/quarterly P&L, balance sheet, cash flow, ownership |
| `GET` | `/stocks/{symbol}/news` | Public | Proxies Member 2 `GET /news/company/{symbol}` with offline demo mock |
| `POST` | `/stocks/{symbol}/explain` | Public | Sends `{language, evidence}` to Member 2 `POST /explain/company` |
| `GET` / `POST` / `DELETE` | `/screeners`, `/screeners/{id}` | User | User-owned saved screener filter presets |

### Market Movement Detective
| Method | Path | Auth | Description |
|---|---|---|---|
| `GET` | `/detective/{symbol}` | Public | Query: `date`, `benchmark`, `include_ai`, `language`. Strict no look-ahead. |
| `POST` | `/detective/{symbol}/explain` | Public | Re-requests Member 2 `POST /explain/market` with `{language, evidence}` |

### Watchlists
| Method | Path | Auth | Description |
|---|---|---|---|
| `GET` / `POST` | `/watchlist` | User | List user watchlists (auto-creates default) / create new list |
| `PATCH` / `DELETE` | `/watchlist/{id}` | User | Rename / update description / delete list |
| `POST` | `/watchlist/{id}/items` | User | Add symbol with optional `alert_above`, `alert_below`, `notes` |
| `PATCH` | `/watchlist/{id}/items/{symbol}` | User | Update threshold alerts |
| `DELETE` | `/watchlist/{id}/items/{symbol}` | User | Remove symbol |

### Paper Portfolio & Investment Journal
| Method | Path | Auth | Description |
|---|---|---|---|
| `GET` | `/portfolio` | User | Holdings, cash, P&L, sector allocation, NIFTY curve, HHI, reconciliation |
| `POST` | `/portfolio/buy` | User | Transactional buy with `idempotency_key`, optional `as_of_date`, optional `journal` |
| `POST` | `/portfolio/sell` | User | Transactional sell (weighted avg cost basis relief) |
| `GET` | `/portfolio/history` | User | Immutable ledger + exact cash reconciliation |
| `POST` | `/portfolio/reset` | User | Confirmed reset (`{"confirm": true}`) preserving ledger integrity |
| `GET` / `POST` | `/portfolio/journal` | User | Private decision log + behavioral analytics |
| `POST` | `/portfolio/journal/feedback` | User | Sends anonymized aggregate stats only to Member 2 `POST /explain/portfolio` |

### Economic Calendar
| Method | Path | Auth | Description |
|---|---|---|---|
| `GET` | `/calendar` | Optional | Filters: `view` (`day|week|month|all`), `anchor_date`, `country`, `category`, `importance`, `q` |
| `GET` | `/events/{id}` | Optional | Event detail with before/after scenarios & verified status |
| `GET` | `/events/{id}/ics` | Public | Downloadable RFC 5545 `.ics` calendar file |
| `GET` | `/calendar/reminders` | User | User's saved event reminders |
| `POST` / `DELETE` | `/events/{id}/reminder` | User | Set / remove reminder |

### Staff-Only Admin Endpoints (for Member 1 Admin UI)
| Method | Path | Auth | Description |
|---|---|---|---|
| `POST` | `/admin/events` | Staff/Admin | Create verified/scheduled calendar event |
| `PATCH` | `/admin/events/{id}` | Staff/Admin | Update event (e.g., publish actual value) |
| `DELETE` | `/admin/events/{id}` | Staff/Admin | Remove event |
| `GET` | `/admin/analytics` | Staff/Admin | Table counts & usage overview |
| `GET` | `/admin/freshness` | Staff/Admin | Latest quote timestamp, provider mode, demo ratios |
| `POST` | `/admin/refresh` | Staff/Admin | Refresh trigger status hook |

## Peer Integration Dependencies
- **Member 1 (Core)**: `GET /api/v1/core/auth/me`, shell navigation routes `/learn/:topic`, `/quiz/interest_rates?article_id=123`, `/calculators/emi?rate=8.5&change=0.25`.
- **Member 2 (AI & News)**: `GET /api/v1/ai/news/company/{symbol}`, `POST /api/v1/ai/explain/company`, `POST /api/v1/ai/explain/market`, `POST /api/v1/ai/explain/portfolio`. All accept `{language, evidence}` and return `{summary, observations, possible_factors, uncertainties, sources}`.
- **Member 4 (Learning)**: Cross-linked via `context.navigate("/learn/...")`, `context.navigate("/quiz/...")`, and `context.navigate("/calculators/emi?rate=8.5&change=0.25")`.

## Shared Demo Scenario (Article 123)
- Date: `2026-12-04`
- Event key: `rbi-mpc-2026-12-article-123`
- Fictional RBI +25 bps repo rate hike linked to `HDFCBANK.NS`, `ICICIBANK.NS`, `SBIN.NS`, `^NSEBANK`, and `related_article_id: 123`.
- Action links open `/calculators/emi?rate=8.5&change=0.25`, `/learn/interest_rates`, and `/quiz/interest_rates?article_id=123`.
