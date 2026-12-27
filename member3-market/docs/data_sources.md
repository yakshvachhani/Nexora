# Data Sources, Formulas & Limitations

## Provider Architecture (`backend/services/market_provider.py`)
- **`offline` (default)**: Deterministic simulated fixtures (`backend/services/fixtures.py`) with 26 Indian companies, 8 Indian indices, 4 global indices, 3 international commodity futures, 3 INR FX pairs, 310 trading days of OHLCV ending `2026-12-24`, and 18 economic events. Every record carries `is_demo = true`.
- **`yfinance`**: Optional lazy-imported adapter for permitted private research and development. Separate `provider_symbol` field isolates vendor tickers from canonical SmartMoney symbols.
- **`licensed`**: Adapter boundary ready for commercial exchange feeds (e.g., NSE Data & Analytics / TrueData / Global Datafeeds).

Live and fictional data are **never** silently mixed. When `ALLOW_LIVE_PROVIDER_FALLBACK_TO_DEMO=false`, live provider errors return explicit HTTP `502`/`503` envelopes.

## Instrument & Commodity Disclaimers
- **Gold (`GC=F`) & Silver (`SI=F`)**: COMEX international USD futures per troy ounce — **not** Indian retail jeweller or MCX INR rates (exclude import duty, GST, and local premiums).
- **Brent Crude (`BZ=F`)**: ICE international benchmark futures in USD per barrel.
- **Currency pairs (`INR=X`, `EURINR=X`, `GBPINR=X`)**: Indicative interbank rates (simulated in demo mode).
- **Global indices**: Session open/close evaluated in their native time zones (`America/New_York`, `Asia/Tokyo`); US session closes overnight relative to NSE IST sessions.

## Sentiment Formula (Documented Rule-Based Gauge)
Computed strictly over the tracked equity universe (excluding observations with missing `percent_change`):

```text
score = 50% × (Advances / (Advances + Declines))
      + 30% × (Share of stocks trading at or above their 52W midpoint)
      + 20% × (Share of sectors with positive average daily return)
```
Labels: `Bearish` (<35), `Cautious` (35–44.9), `Neutral` (45–54.9), `Constructive` (55–69.9), `Bullish` (≥70).

## Technical Indicators (`backend/services/indicators.py`)
- **SMA (20/50/200)**: Simple arithmetic mean. Warm-up: `period - 1`. Missing points are never silently imputed.
- **EMA (20)**: Exponential smoothing (`k = 2 / (period + 1)`), seeded with initial SMA.
- **RSI (14)**: Wilder's smoothed Relative Strength Index (`0–100`). Warm-up: 15 sessions.
- **MACD (12,26,9)**: `EMA(12) - EMA(26)`, Signal `EMA(9)` of MACD, Histogram `MACD - Signal`. Warm-up: 34 sessions.
- **Bollinger Bands (20,2)**: `SMA(20) ± 2 × population standard deviation`.
- **Comparison Normalization**: Inner join on common trading dates across selected securities, rebased to `100.00`. Excluded non-overlapping date count is explicitly returned.

## Paper Trading Fee & Cost Basis Model
- Starting grant: `₹1,00,000.00` virtual cash **exactly once** per user.
- Simulated brokerage: `0.05%` on buy and sell gross value (configurable via `PAPER_BROKERAGE_RATE`).
- Simulated STT: `0.10%` on sell gross value (configurable via `PAPER_STT_SELL_RATE`).
- Cost basis: Weighted Average Cost (`avg_cost`).
- Historical replay (`as_of_date`) restricts execution and valuation quotes strictly to `trade_date <= as_of_date`.
