# SmartMoney — Member 2: AI & Financial News Intelligence

> **Assigned folder:** `member2-ai/` | **Branch:** `feature/ai-intelligence` | **Port:** `8001` | **DB Prefix:** `ai_*` | **CSS Prefix:** `sm-ai-`

## Overview

Member 2 delivers the project's **AI Gateway**, **Financial News Ingestion & Explainer**, **Personalized News-to-Wallet Impact**, **Ask SmartMoney** (full-page + compact floating chat), and **Financial Scam Detector**, localized in **English (`en`)**, **Hindi (`hi`)**, and **Gujarati (`gu`)**.

## Quick Setup & Run

```bash
cd member2-ai
python -m venv .venv
# Windows PowerShell: .venv\Scripts\Activate.ps1
# macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
copy .env.example .env
```

### Database Setup (MySQL 8 — `smartmoney`)

```bash
mysql -u smartmoney_user -p smartmoney < database/schema.sql
```

> In local development when `MYSQL_PASSWORD` is empty and `DEMO_MODE=true`, the service automatically falls back to a local SQLite dev database (`member2_local_dev.sqlite3`) and seeds **21 clearly labeled fictional demo scenarios** (including shared **Article 123**) plus **9 scam rules**.

### Start the Service (API + Frontend Module Assets)

```bash
uvicorn backend.main:app --host 0.0.0.0 --port 8001 --reload
```

- **Health Check:** `http://localhost:8001/health`
- **API Docs (Swagger):** `http://localhost:8001/docs`
- **Standalone Dev UI:** `http://localhost:8001/frontend/standalone.html`
- **Module Asset URL (for Member 1):** `http://localhost:8001/frontend/module.js`

### Run Automated Tests

```bash
pytest -v
```

## Key Features Implemented

- **21 Labeled Demo Scenarios** (Article 123 in `en`/`hi`/`gu`, crude/petrol ₹4,000 demo, rupee depreciation, stock decline, SaaS IPO, Surat diamond/textile/tariff cautions, UPI safety, MSME, retiree FD, freelancer tax).
- **Structured Explainer (`/news/:id`)** separating **Reported Facts**, **Interpretations**, and **Hypothetical Scenarios**, with `beginner`, `intermediate`, `advanced`, and `eli15` modes, browser speech playback, related event clustering, compare-2-articles on `/news`, and links to Member 4 lessons & quizzes.
- **Personalized Impact (`/impact/:articleId`)** with **One News, Multiple Perspectives** (never alters saved profile), policy-vs-lender distinction, **Surat Local Economy Impact**, and **Member 4 Calculator Proxy** (₹4,000 petrol +5%/+10%/+15% and Article 123 ₹5,00,000 8.50% → 8.75%).
- **AI Provider Gateway** (`backend/services/ai_provider.py`): Gemini default + OpenAI-ready abstraction, Pydantic validation, timeouts, bounded retries, per-user rate limit, `ai_cache`, `ai_usage_logs`, strict untrusted-data isolation, honest `template` fallback labels.
- **Ask SmartMoney** (`/chat` + exported `mountChat()`): opt-in history, user-isolated threads, saved answers, copy, speech playback, article context, and Member 3 stock facts lookup.
- **Financial Scam Detector** (`/scam-detector`): 9 configurable rules, immediate PII/OTP/PAN/Aadhaar/UPI redaction, zero raw-text storage/logging, never fetches URLs, detects benign "never share OTP" reminders, and displays official Indian reporting links (1930, cybercrime.gov.in, RBI Sachet, SEBI SCORES).
- **Staff-Only `/admin/*` Endpoints** for news moderation, featured stories, categories, AI explanation review, reports, source reviews, usage telemetry, and scam rules.

## Known Limitations & Remaining Integration Tasks

- Live Gemini/OpenAI, MySQL 8, Member 1 auth/profile, Member 3 market quotes, and Member 4 calculators/glossary require the corresponding env keys and sibling services to be running.
- Browser speech-to-text microphone input is intentionally omitted when unsupported or unauthenticated; Web Speech TTS (`Listen`) is included.
- Automated test execution could not be run in this environment because `run_command` could not locate `powershell` in `%PATH%`; please run `pytest -v` and open `/frontend/standalone.html` locally after installing dependencies.
