# SmartMoney — Member 3: Market Intelligence

> From Financial News to Financial Knowledge.  
> **Folder:** `member3-market/` | **Service Port:** `8002` | **DB Prefix:** `market_*` | **CSS Prefix:** `sm-market-`

Independent full-stack market data, screening, company research, charting, movement detective, watchlists, virtual paper trading, investment journal, and economic calendar module for the SmartMoney platform.

## Key Features
- **Market Data Engine**: Provider interface (`offline` fixtures, optional `yfinance` research adapter, `licensed` commercial boundary), canonical vs provider symbol separation, 26 Indian NSE equities, 8 Indian benchmarks/sectors, 4 global indices, 3 international commodity futures (clearly distinguished from Indian retail prices), 3 INR FX pairs, ~310 trading sessions of deterministic OHLCV.
- **Market Overview & Screener (`/markets`)**: Index tiles & interactive chart, breadth bar & documented sentiment formula, movers (gainers/losers/active/volume/52W), sector heatmap, global/commodity/FX panels, autocomplete, multi-factor screening, sorting, pagination, saved screeners, CSV export, and up-to-4 company comparison.
- **Company Research (`/stocks/:symbol`)**: Fundamentals (`N/A` distinct from `0`), annual/quarterly P&L, balance sheet & cash flow tables + revenue/profit chart, shareholding donut, corporate actions, business overview, Chart.js Area/Line/OHLC Candle charts with SMA/EMA/Bollinger/RSI/MACD & normalized benchmark comparison, Member 2 news integration, and AI beginner explanation with deterministic offline fallback.
- **Market Movement Detective (`/market-detective`)**: Strict no-look-ahead investigation enforcing `trade_date <= cut_off_date`, relative return in percentage points, 20D volume ratio, similar historical moves, clickable event timeline markers, ranked evidence separated from AI narration, and missing evidence audit. Includes pre-built case studies: `TECHM.NS` fictional sharp decline (`2026-11-12`) and `HDFCBANK.NS` shared Article 123 RBI +25 bps scenario (`2026-12-04`).
- **Watchlists (`/watchlist`)**: Multi-list CRUD, search, sorting, threshold alerts (`above`/`below`).
- **Virtual Paper Portfolio (`/portfolio`)**: ₹1,00,000 granted once, server-selected simulated prices, `DECIMAL` arithmetic, MySQL row locks (`FOR UPDATE`), per-user idempotency keys, simulated brokerage & STT fees, historical replay mode, NIFTY 50 benchmark comparison, sector allocation & HHI diversification, immutable ledger reconciliation, and confirmed reset.
- **Investment Journal (`/portfolio?tab=journal`)**: Pre-trade reason tagging, private thesis notes, behavioral analytics, and anonymized AI coaching via Member 2 (`POST /explain/portfolio` — zero identities or raw notes sent).
- **Economic & Corporate Calendar (`/calendar`)**: Day/week/month/all views, country/category/importance filters, verified vs demo date badges, before/after scenarios, `.ics` export, user reminders, and staff-only `/admin/*` CRUD endpoints.
- **Multilingual UI**: Complete English (`en`), Hindi (`hi`), and Gujarati (`gu`) translation dictionaries with Indian numbering (`₹1,00,000.00`) and IST timestamps.

## Quick Start (Standalone Offline Demo)

```bash
cd member3-market
pip install -r requirements.txt
cp .env.example .env
# Optional for MySQL 8: set DATABASE_URL in .env and run database/schema.sql
python database/seed_demo.py
uvicorn backend.main:app --host 0.0.0.0 --port 8002 --reload
```

Open:
- Standalone UI: `http://localhost:8002/frontend/standalone.html`
- Interactive API docs: `http://localhost:8002/docs`
- Health check: `http://localhost:8002/health`

## Running Tests

```bash
pytest tests -v
```

## Documentation
- [API Contract & Handoff](docs/api_contract.md)
- [Data Sources, Formulas & Limitations](docs/data_sources.md)
- [Frontend Integration Guide](docs/frontend_integration.md)
- [Database Schema & Setup](database/README.md)

## Demonstration Data Notice
All included prices, fundamentals, company filings, and scenario events are **simulated offline demonstration datasets** (`is_demo: true`). They are not live market quotes and do not constitute investment advice or buy/sell recommendations.
