# Member 3 Database Documentation (`market_*` tables)

Database: `smartmoney` (MySQL 8, `InnoDB`, `utf8mb4_unicode_ci`, UTC timestamps).  
For standalone offline development and unit tests, SQLAlchemy also supports SQLite (`market_dev.sqlite3`).

## Owned Tables (20)

| Table | Purpose | Key Constraints |
|---|---|---|
| `market_sectors` | 8 Indian equity sectors & benchmarks | `UNIQUE(code)` |
| `market_instruments` | Canonical vs provider symbols, exchange, currency, unit, timezone, demo flag | `UNIQUE(symbol)` |
| `market_companies` | Business model, products, customers, competitors, ownership, disclosures | `UNIQUE(instrument_id)` |
| `market_historical_prices` | Daily OHLCV + adjusted close (`DECIMAL(18,4)`) | `UNIQUE(instrument_id, trade_date)` |
| `market_current_quotes` | Latest normalized quote snapshot, 52W high/low, freshness, source | `UNIQUE(instrument_id)` |
| `market_fundamentals` | Valuation, profitability, growth, leverage (`NULL` = unavailable, distinct from `0`) | `UNIQUE(instrument_id)` |
| `market_financial_statements` | Annual & quarterly P&L, balance sheet, cash flow JSON line items | `UNIQUE(instrument_id, statement_type, period_type, period_label)` |
| `market_corporate_actions` | Dividends, splits, bonuses, results, announcements | `INDEX(instrument_id, ex_date)` |
| `market_watchlists` | User-owned watchlists | `UNIQUE(user_id, name)` |
| `market_watchlist_items` | Watchlist stocks + threshold alerts (`alert_above`, `alert_below`) | `UNIQUE(watchlist_id, instrument_id)` |
| `market_saved_screeners` | User-saved screener filter presets | `UNIQUE(user_id, name)` |
| `market_portfolios` | Virtual paper portfolio (`₹1,00,000.00` funded once, `DECIMAL(18,2)`) | `UNIQUE(user_id)` |
| `market_holdings` | Open positions (`DECIMAL(18,6)` qty, weighted avg cost) | `UNIQUE(portfolio_id, instrument_id)` |
| `market_transactions` | Immutable append-only cash & trade ledger | `UNIQUE(user_id, idempotency_key)` |
| `market_portfolio_snapshots` | Daily equity curve + NIFTY 50 close for normalized comparison | `UNIQUE(portfolio_id, snapshot_date)` |
| `market_investment_journal` | Pre-trade reason category, confidence, thesis note, closed outcome | `FK portfolio_id, transaction_id` |
| `market_economic_events` | Macro, RBI, Fed, budget, IPO, results, corporate actions, holidays | `UNIQUE(event_key)` |
| `market_event_reminders` | Per-user event reminders | `UNIQUE(user_id, event_id)` |
| `market_movement_analysis` | Stored detective snapshots with `data_cut_off_date` & ranked evidence | `INDEX(symbol, analysis_date)` |
| `market_data_cache` | TTL cache payload table | `UNIQUE(cache_key)` |

## MySQL 8 Setup

```bash
mysql -u root -p smartmoney < database/schema.sql
mysql -u root -p smartmoney < database/migrations/002_seed_market_demo_data.sql
python database/seed_demo.py
```

## Ownership & Safety Notes
- All monetary columns use `DECIMAL(18,2)` / `DECIMAL(18,4)`; quantities use `DECIMAL(18,6)`.
- No `core_`, `ai_`, or `learn_` tables are created, altered, or queried directly.
- Portfolio buys, sells, and resets execute in transactions with `SELECT ... FOR UPDATE` on MySQL and per-user `idempotency_key`.
- `SUM(market_transactions.net_cash_delta)` strictly equals `market_portfolios.cash_balance` at all times, including after confirmed resets.
