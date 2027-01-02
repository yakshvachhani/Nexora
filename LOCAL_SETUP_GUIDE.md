# Nexora (SmartMoney) — Local Setup Guide

This guide walks teammates through setting up and running the **Nexora / SmartMoney** microservices locally on Windows, macOS, or Linux.

---

## 1. Architecture & Required Ports

Nexora is split into independent FastAPI backend services that also serve their own vanilla ES-module frontends under `/frontend/`:

| Service | Folder | Port | API Prefix | Health Endpoint | Standalone UI |
| --- | --- | --- | --- | --- | --- |
| **Member 1 — Core Shell** *(source missing in GitHub — see Section 9)* | `Member_1/member1-core` | `8000` (reserved) | `/api/v1/core` | — | — |
| **Member 2 — AI & News Intelligence** | `member2-ai` | **`8001`** | `/api/v1/ai` | `GET http://localhost:8001/health` | `http://localhost:8001/frontend/standalone.html` |
| **Member 3 — Market Intelligence** | `member3-market` | **`8002`** | `/api/v1/market` | `GET http://localhost:8002/health` | `http://localhost:8002/frontend/standalone.html` |
| **Member 4 — Learning & Calculators** | `member4-learning` | **`8003`** | `/api/v1/learning` | `GET http://localhost:8003/health` | `http://localhost:8003/frontend/standalone.html` |

---

## 2. Required Python & Node.js Versions

- **Python**: **`3.12` or `3.13`** (`>=3.12, <3.14`)
  - Verified on Python `3.13.7` (and `Member_1` environment used `3.12.10`).
  - `member3-market/requirements.txt` restricts `yfinance` to `python_version < "3.14"`, so avoid Python `3.14+`.
- **Node.js**: **Not required** for `member2-ai`, `member3-market`, or `member4-learning`.
  - There is no `package.json`, npm build step, or Node bundler in the repository; all frontends are vanilla JavaScript ES modules (`frontend/module.js`, `frontend/standalone.html`, `frontend/module.css`) served directly by FastAPI `StaticFiles`.

---

## 3. Clone & Dependency Installation

```bash
git clone https://github.com/yakshvachhani/Nexora.git
cd Nexora
```

Create a separate virtual environment and install dependencies for each service you want to run.

### Windows (PowerShell)

```powershell
# Member 2 (AI & News)
cd member2-ai
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
deactivate
cd ..

# Member 3 (Market Intelligence)
cd member3-market
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
deactivate
cd ..

# Member 4 (Learning & Calculators)
cd member4-learning
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
deactivate
cd ..
```

### macOS / Linux (bash/zsh)

```bash
for svc in member2-ai member3-market member4-learning; do
  (
    cd "$svc"
    python3 -m venv .venv
    source .venv/bin/activate
    pip install -r requirements.txt
  )
done
```

> **Note for `member2-ai` tests**: `pytest-asyncio` is listed in `member2-ai/requirements.txt`; ensure you install from `requirements.txt` inside the `.venv` so async unit tests run properly.

---

## 4. Environment Files (`.env`) to Create

`.env` files are gitignored and **not** stored in GitHub. Each teammate must create three local `.env` files from the provided `.env.example` templates:

1. `member2-ai/.env` (copy from `member2-ai/.env.example`)
2. `member3-market/.env` (copy from `member3-market/.env.example`)
3. `member4-learning/.env` (copy from `member4-learning/.env.example`)

### Windows (PowerShell)

```powershell
Copy-Item member2-ai\.env.example member2-ai\.env
Copy-Item member3-market\.env.example member3-market\.env
Copy-Item member4-learning\.env.example member4-learning\.env
```

### macOS / Linux

```bash
cp member2-ai/.env.example member2-ai/.env
cp member3-market/.env.example member3-market/.env
cp member4-learning/.env.example member4-learning/.env
```

> **Security rule**: Never commit `.env` files and never place `SUPABASE_SECRET_KEY`, `DATABASE_URL` passwords, or AI API keys into frontend files or `.env.example`.

---

## 5. Complete Environment Variable Reference

### A. Shared Supabase Auth & PostgreSQL Variables (All 3 Services)

| Variable | Required? | Description / Example |
| --- | --- | --- |
| `DATABASE_URL` | Required for Supabase Postgres (optional for local SQLite dev) | `postgresql+psycopg://postgres.<project-ref>:<URL_ENCODED_DB_PASSWORD>@<pooler-host>:6543/postgres?sslmode=require` |
| `DB_POOL_SIZE` | Optional | SQLAlchemy pool size for Postgres/MySQL (default: `5`) |
| `DB_MAX_OVERFLOW` | Optional | Extra overflow connections per service (default: `10`) |
| `DB_POOL_RECYCLE` | Optional | Recycle idle connections in seconds (default: `300`) |
| `SUPABASE_URL` | Required for Supabase Auth | `https://<project-ref>.supabase.co` |
| `SUPABASE_PUBLISHABLE_KEY` | Optional (configured for project) | `sb_publishable_...` |
| `SUPABASE_SECRET_KEY` | Backend-only (keep secret) | `sb_secret_...` |
| `SUPABASE_JWKS_URL` | Required for JWT verification | `https://<project-ref>.supabase.co/auth/v1/.well-known/jwks.json` |
| `SUPABASE_JWT_AUDIENCE` | Optional | Expected JWT `aud` claim (default: `authenticated`) |
| `SUPABASE_JWT_ISSUER` | Optional | Expected JWT `iss` claim (defaults to `<SUPABASE_URL>/auth/v1` when `SUPABASE_URL` is set) |
| `SUPABASE_JWKS_CACHE_TTL_SECONDS` | Optional | JWKS cache lifetime in seconds (default: `3600`) |

> **URL-encoding tip**: If your Supabase database password contains special characters such as `@`, `#`, `:`, `/`, or `?`, URL-encode them in `DATABASE_URL` (for example `@` → `%40`, `#` → `%23`).

### B. `member2-ai/.env` Variables (`member2-ai/backend/config.py`)

| Variable | Default | Notes |
| --- | --- | --- |
| `APP_ENV` | `development` | `development`, `test`, or `production` |
| `SERVICE_NAME` | `smartmoney-member2-ai` | Service identifier in `/health` |
| `HOST` | `0.0.0.0` | Uvicorn bind host |
| `PORT` | `8001` | Service port |
| `LOG_LEVEL` | `INFO` | Logging level |
| `CORS_ORIGINS` | `http://localhost:8000,...` | Comma-separated allowed origins |
| `MYSQL_HOST` | `127.0.0.1` | Used only if `DATABASE_URL` is empty and `MYSQL_PASSWORD` is set |
| `MYSQL_PORT` | `3306` | MySQL port |
| `MYSQL_USER` | `smartmoney_user` | MySQL user |
| `MYSQL_PASSWORD` | `""` | Leave empty unless using MySQL 8 instead of Postgres/SQLite |
| `MYSQL_DATABASE` | `smartmoney` | MySQL schema name |
| `CORE_API_BASE` | `http://localhost:8000/api/v1/core` | Member 1 base URL |
| `AI_API_BASE` | `http://localhost:8001/api/v1/ai` | Member 2 base URL |
| `MARKET_API_BASE` | `http://localhost:8002/api/v1/market` | Member 3 base URL |
| `LEARNING_API_BASE` | `http://localhost:8003/api/v1/learning` | Member 4 base URL |
| `DEMO_MODE` | `true` | Seeds demo articles/scam rules on startup and enables SQLite fallback when `DATABASE_URL` is unset |
| `ALLOW_DEMO_AUTH` | `false` (template sets `true` for dev) | Allows `demo-local-token` / unauthenticated dev identity when `APP_ENV` is `development`/`test` |
| `ALLOW_CROSS_SERVICE_MOCKS` | `true` | Enables local fallback fixtures when peer services are offline |
| `DEMO_USER_ID` | `1` | Demo user integer ID |
| `DEMO_USER_NAME` | `Demo User` | Demo display name |
| `DEMO_USER_ROLE` | `user` | Demo user role |
| `ENABLE_ADMIN_DEMO_ROLE` | `false` | Grants `admin` to demo user when `true` |
| `AI_PROVIDER` | `gemini` | `gemini` or `openai` (falls back to `template` when keys are unset) |
| `GEMINI_API_KEY` | `""` | Optional Gemini API key (backend-only) |
| `GEMINI_MODEL` | `gemini-2.0-flash` | Gemini model ID |
| `OPENAI_API_KEY` | `""` | Optional OpenAI API key (backend-only) |
| `OPENAI_MODEL` | `gpt-4o-mini` | OpenAI model ID |
| `AI_TIMEOUT_SECONDS` | `12.0` | Upstream AI request timeout |
| `AI_MAX_RETRIES` | `2` | Bounded retry count |
| `AI_MAX_INPUT_CHARS` | `6000` | Input length cap after PII redaction |
| `AI_RATE_LIMIT_PER_MINUTE` | `30` | Per-user AI rate limit |
| `AI_CACHE_TTL_SECONDS` | `21600` | Cache TTL for AI responses |
| `NEWS_INGEST_ENABLED` | `false` | Enables background/manual live feed ingestion |
| `NEWS_INGEST_INTERVAL_MINUTES` | `60` | Ingestion interval |
| `NEWS_HTTP_TIMEOUT_SECONDS` | `10.0` | Feed fetch timeout |
| `GDELT_ENABLED` | `true` | Enable GDELT news source |
| `RSS_ENABLED` | `true` | Enable RSS news sources |

### C. `member3-market/.env` Variables (`member3-market/backend/config.py`)

| Variable | Default | Notes |
| --- | --- | --- |
| `APP_NAME` | `SmartMoney Market Intelligence` | Service title |
| `APP_ENV` | `development` | `development`, `test`, or `production` |
| `APP_HOST` | `0.0.0.0` | Uvicorn bind host |
| `APP_PORT` | `8002` | Service port |
| `API_PREFIX` | `/api/v1/market` | API route prefix |
| `CORE_API_BASE` | `http://localhost:8000/api/v1/core` | Member 1 base URL |
| `AI_API_BASE` | `http://localhost:8001/api/v1/ai` | Member 2 base URL |
| `LEARNING_API_BASE` | `http://localhost:8003/api/v1/learning` | Member 4 base URL |
| `CORS_ORIGINS` | `http://localhost:3000,...` | Comma-separated allowed origins |
| `MARKET_DATA_PROVIDER` | `offline` | `offline`, `yfinance`, or `licensed` |
| `CACHE_TTL_SECONDS` | `300` | Market quote cache TTL |
| `REFRESH_INTERVAL_MINUTES` | `15` | Quote refresh interval |
| `ALLOW_LIVE_PROVIDER_FALLBACK_TO_DEMO` | `false` | Whether live provider errors fall back to demo data |
| `LICENSED_PROVIDER_BASE_URL` | `""` | Optional commercial market feed URL |
| `LICENSED_PROVIDER_API_KEY` | `""` | Optional commercial feed API key (backend-only) |
| `PAPER_INITIAL_CASH` | `100000.00` | Starting virtual cash (`₹1,00,000.00`) |
| `PAPER_BROKERAGE_RATE` | `0.0005` | Simulated brokerage rate (`0.05%`) |
| `PAPER_STT_SELL_RATE` | `0.0010` | Simulated STT on sell (`0.10%`) |
| `PAPER_MAX_QUOTE_AGE_MINUTES` | `20160` | Max quote staleness for live quotes |
| `PAPER_ALLOW_DEMO_EXECUTION` | `true` | Allow paper trades on simulated demo quotes |
| `DEMO_AUTH_ENABLED` | `true` | Accepts `demo-user-token`, `demo-user-2-token`, `demo-admin-token`, or `X-Demo-User` in non-production |
| `STRICT_AUTH_TIMEOUT_SECONDS` | `5.0` | Timeout when verifying via Core auth |
| `AUTO_SEED_ON_STARTUP` | `true` | Seeds 44 instruments & historical bars on startup |

### D. `member4-learning/.env` Variables (`member4-learning/backend/config.py`)

| Variable | Default | Notes |
| --- | --- | --- |
| `SERVICE_NAME` | `member4-learning` | Service identifier |
| `SERVICE_PORT` | `8003` | Service port |
| `API_PREFIX` | `/api/v1/learning` | API route prefix |
| `CORE_API_BASE` | `http://localhost:8000/api/v1/core` | Member 1 base URL |
| `AI_API_BASE` | `http://localhost:8001/api/v1/ai` | Member 2 base URL |
| `MARKET_API_BASE` | `http://localhost:8002/api/v1/market` | Member 3 base URL |
| `LEARNING_API_BASE` | `http://localhost:8003/api/v1/learning` | Member 4 base URL |
| `ALLOWED_ORIGINS` | `http://localhost:8000,...` | Comma-separated allowed origins |
| `DEMO_AUTH_MODE` | `false` | Set `true` only for isolated local testing without JWT/Core auth |
| `DEMO_USER_ID` | `1` | Demo user integer ID |
| `DEMO_USER_NAME` | `Demo User` | Demo user display name |
| `DEMO_USER_ROLES` | `learner` | Comma-separated demo roles |
| `SERVICE_TIMEOUT_SECONDS` | `5.0` | Outbound HTTP client timeout |

---

## 6. Database Setup & Migrations

### Option 1: Shared Supabase PostgreSQL (Recommended for Team Sync)

1. Obtain the project `DATABASE_URL` and `SUPABASE_*` values from the project owner (via your secure team channel—never commit them).
2. Set `DATABASE_URL` in all three `.env` files (`postgresql+psycopg://...` or `postgresql://...` — `backend/config.py` normalizes `postgres://` and `postgresql://` to `postgresql+psycopg://` automatically, adds `sslmode=require` for non-local hosts, and disables prepared statements for Supavisor port `6543`).
3. Run the idempotent Python migration & seed scripts (safe to run multiple times; uses `CREATE TABLE IF NOT EXISTS` and preserves existing data):

```bash
# Run from the repository root (with each service's virtualenv or shared dependencies active)
python member2-ai/database/migrate.py
python member3-market/database/seed_demo.py
python member4-learning/database/migrate.py
```

4. *(Optional)* Raw PostgreSQL DDL migration files are also available if you ever inspect or apply schemas in the Supabase SQL Editor:
   - `member2-ai/database/migrations/002_postgresql_schema.sql` (17 `ai_*` tables)
   - `member3-market/database/migrations/003_postgresql_schema.sql` (20 `market_*` tables)
   - `member4-learning/database/migrations/002_postgresql_schema.sql` (23 `learn_*` tables)

### Option 2: Isolated Local SQLite (Offline Development)

- **`member2-ai`**: Leave `DATABASE_URL=` empty and `MYSQL_PASSWORD=` empty with `DEMO_MODE=true` → automatically uses `member2-ai/member2_local_dev.sqlite3`.
- **`member3-market`**: Omit or comment out `DATABASE_URL` → defaults to `member3-market/market_dev.sqlite3`.
- **`member4-learning`**: Set `DATABASE_URL=sqlite:///./member4_learning_dev.db` → uses local SQLite.

---

## 7. Starting Backend & Frontend Services

Open **three separate terminals** (one per service). FastAPI automatically serves both the REST API and the frontend static assets (`/frontend/`) from the same process.

### Terminal 1 — Member 2 (`8001`)

```powershell
cd member2-ai
.\.venv\Scripts\Activate.ps1
uvicorn backend.main:app --host 0.0.0.0 --port 8001 --reload
```

### Terminal 2 — Member 3 (`8002`)

```powershell
cd member3-market
.\.venv\Scripts\Activate.ps1
uvicorn backend.main:app --host 0.0.0.0 --port 8002 --reload
```

### Terminal 3 — Member 4 (`8003`)

```powershell
cd member4-learning
.\.venv\Scripts\Activate.ps1
uvicorn backend.main:app --host 0.0.0.0 --port 8003 --reload
```

*(On macOS/Linux, replace `.\.venv\Scripts\Activate.ps1` with `source .venv/bin/activate`.)*

---

## 8. How to Verify Everything Is Running

### 1. Health & Swagger Docs

Check each service's `/health` endpoint (via browser or `curl` / `Invoke-RestMethod`):

- `http://localhost:8001/health` → expect `"status": "ok"`, `"database_driver": "postgresql"` (or `"sqlite-dev"`), and `"supabase_auth_configured": true` (when `SUPABASE_URL` / `SUPABASE_JWKS_URL` is set).
- `http://localhost:8002/health` → expect `"status": "healthy"`, `"database_driver": "postgresql"` (or `"sqlite-dev"`), and `"supabase_auth_configured": true`.
- `http://localhost:8003/health` → expect `"status": "ok"`, `"database_connected": true`, `"database_driver": "postgresql"` (or `"sqlite-dev"`), and `"supabase_auth_configured": true`.

Interactive API docs:
- Member 2: `http://localhost:8001/docs`
- Member 3: `http://localhost:8002/docs`
- Member 4: `http://localhost:8003/docs`

### 2. Frontend UIs

Open each standalone UI harness in your browser:
- News, Explainer, Chat & Scam Detector: `http://localhost:8001/frontend/standalone.html`
- Market Overview, Screener, Detective & Paper Portfolio: `http://localhost:8002/frontend/standalone.html`
- Learning Courses, Calculators, Simulator & Quizzes: `http://localhost:8003/frontend/standalone.html`

### 3. Automated Tests

```powershell
# Member 2 (from member2-ai/)
cd member2-ai
.\.venv\Scripts\Activate.ps1
python -m pytest tests/test_supabase_integration.py -v
# Note: full test_member2_api.py requires pytest-asyncio installed in .venv

# Member 3 (from member3-market/)
cd ..\member3-market
.\.venv\Scripts\Activate.ps1
python -m pytest tests/test_supabase_integration.py tests/test_frontend_contract.py -v

# Member 4 (from member4-learning/ or repo root)
cd ..\member4-learning
.\.venv\Scripts\Activate.ps1
python -m pytest tests -v
```

---

## 9. Files & Configurations Missing from GitHub

Teammates cloning the repository should be aware of the following items that are **not** present in GitHub:

1. **All `.env` files (`member2-ai/.env`, `member3-market/.env`, `member4-learning/.env`)**
   - Excluded by `.gitignore` to protect database passwords, Supabase secret keys, and optional Gemini/OpenAI keys. Request the shared dev `SUPABASE_*` values and Supabase `DATABASE_URL` password out-of-band from the project maintainer.
2. **All virtual environments (`.venv/`)**
   - Not tracked for `member2-ai`, `member3-market`, or `member4-learning`; each teammate must create `.venv` and run `pip install -r requirements.txt`.
3. **`Member_1/member1-core/` Python source code (`.py` files)**
   - In the current GitHub history (`78b420a`), `Member_1/member1-core/` only contains `.venv/`, `__pycache__/*.pyc` bytecode files, and `smartmoney_core_dev.db` — the actual `.py` source files (and any Member 1 frontend shell files) were never committed.
   - **Impact**: Port `8000` (`Member_1`) cannot be started from this repository alone. Services `member2-ai`, `member3-market`, and `member4-learning` run independently via their standalone frontends (`/frontend/standalone.html`) and authenticate via Supabase JWKS (`SUPABASE_JWKS_URL`) or demo auth toggles until `Member_1` source files are added to the repository.
4. **Optional external API keys**
   - `GEMINI_API_KEY` / `OPENAI_API_KEY` in `member2-ai/.env` (if omitted, Member 2 automatically uses honest deterministic `template` fallbacks).
   - `LICENSED_PROVIDER_BASE_URL` / `LICENSED_PROVIDER_API_KEY` in `member3-market/.env` (optional; `MARKET_DATA_PROVIDER=offline` works out of the box with demo market data).
