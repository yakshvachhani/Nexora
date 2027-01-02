"""Ask SmartMoney Chat Service — Free Live-Grounded Developer Assistant.

Works 100% FREE out-of-the-box with ZERO paid API keys:
- Pulls LIVE real-time Indian financial news from free public RSS feeds (ET, Livemint, RBI, Google News).
- Computes exact inline EMI, SIP, and Rule-of-72 calculations in Indian Rupees (₹).
- Detects suspicious scam/phishing messages inline (redacts PII, never stores raw text, never opens URLs).
- Looks up stock facts from Member 3 (/stocks/{symbol}) without inventing quotes.
- Answers personal finance questions in English, Hindi, and Gujarati.
- Automatically upgrades to FREE developer LLM tiers (Gemini AI Studio / Groq Llama 3.3 / OpenRouter Free)
  whenever a key is configured in member2-ai/.env.
"""

from __future__ import annotations

import re
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Tuple

from sqlalchemy import desc
from sqlalchemy.orm import Session, joinedload, selectinload

from backend.models.ai_models import Article, ChatMessage, ChatSession
from backend.services.ai_provider import generate_chat_reply_with_fallback
from backend.services.intelligence_service import build_article_facts, localize_article
from backend.services.live_news import get_live_news
from backend.services.scam_service import analyze_scam_text
from backend.services.service_clients import fetch_stock_facts
from backend.utils.constants import format_inr, normalize_language

_SYMBOL_REGEX = re.compile(
    r"\b([A-Z]{2,12}\.NS|RELIANCE|TCS|INFY|HDFCBANK|ICICIBANK|SBIN|TATAMOTORS|WIPRO|ITC|LT|AXISBANK|KOTAKBANK|BHARTIARTL|BAJFINANCE|TECHM)\b"
)

_NEWS_INTENT_WORDS = (
    "news", "headline", "headlines", "today", "todays", "today's",
    "latest", "update", "updates", "briefing", "happening", "trending",
    "breaking", "market update", "live news",
    "समाचार", "खबर", "खबरें", "તાજા", "સમાચાર",
)
_ARTICLE_REF_WORDS = (
    "this article", "this story", "article #", "above article", "this news",
    "explain this", "summarize this", "what does this", "इस लेख", "આ લેખ",
)
_SCAM_CHECK_TRIGGERS = (
    "digital arrest", "anydesk", "teamviewer", "guaranteed 10x", "double your money",
    "double money", "vip telegram", "whatsapp group", "bit.ly/", "tinyurl.com/",
    "kyc expir", "account will be blocked", "electricity will be disconnected",
    "upi pin to receive", "like youtube videos", "is this a scam", "check scam",
    "share otp", "sebi approved tip", "cbi officer", "prepaid task",
)

# Concise, free built-in personal finance knowledge base (educational, no buy/sell advice).
_FINANCE_TOPICS: List[Tuple[Tuple[str, ...], str]] = [
    (
        ("sip", "systematic investment", "mutual fund", "index fund", "nifty 50", "elss"),
        "SIP & Mutual Funds:\n"
        "• A SIP (Systematic Investment Plan) invests a fixed amount every month, averaging your purchase price over market ups and downs (rupee-cost averaging).\n"
        "• Broad index funds (like Nifty 50 / Sensex funds) usually have low expense ratios and suit long-term (5+ year) beginners.\n"
        "• Tip: Ask me right here like \"SIP 5000 for 10 years at 12%\" to calculate maturity, or open /calculators.",
    ),
    (
        ("repo rate", "rbi", "monetary policy", "interest rate", "central bank", "emi", "home loan", "loan"),
        "Repo Rate & Bank Loans / EMI:\n"
        "• The repo rate is the rate at which the RBI lends short-term funds to commercial banks.\n"
        "• When the repo rate rises, banks' borrowing costs can rise — floating-rate home/personal loan EMIs or tenures may increase ONLY if your lender resets its benchmark-linked rate.\n"
        "• Fixed-rate loans stay unchanged until reset. Tip: Ask me \"EMI 500000 at 8.5% for 60 months\" or open /calculators.",
    ),
    (
        ("inflation", "cpi", "wpi", "price rise", "expensive", "purchasing power", "महंगाई", "મોંઘવારી"),
        "Inflation Basics:\n"
        "• Inflation measures how fast average prices of goods and services rise over time, reducing purchasing power.\n"
        "• If inflation is 6% and your savings account earns 3%, your money loses real value each year.\n"
        "• Track CPI/food/fuel drivers in /news and test inflation impact using /calculators.",
    ),
    (
        ("petrol", "diesel", "fuel", "crude", "oil price"),
        "Fuel & Crude Oil Impact:\n"
        "• International crude prices influence India's import bill, transport costs, and inflation, though domestic retail petrol/diesel prices also depend on taxes and refinery margins.\n"
        "• Example: A ₹4,000 monthly fuel budget rises by ₹200 (+5%), ₹400 (+10%), or ₹600 (+15%) if prices move accordingly.",
    ),
    (
        ("scam", "fraud", "otp", "kyc", "phishing", "fake", "upi", "telegram", "whatsapp", "ponzi", "धोखाधड़ी", "છેતરપિંડી"),
        "Scam & UPI Safety:\n"
        "• Never share OTPs, UPI PINs, ATM PINs, CVVs, or Aadhaar/PAN images with anyone calling about 'KYC expiry', 'digital arrest', or 'guaranteed double returns'.\n"
        "• You NEVER need to enter a UPI PIN or scan a QR code to RECEIVE money.\n"
        "• Official Indian reporting: call 1930, visit cybercrime.gov.in, or check RBI Sachet / SEBI SCORES. Paste suspicious messages safely in /scam-detector (raw text is never stored).",
    ),
    (
        ("tax", "income tax", "80c", "new regime", "old regime", "gst", "itr", "tds", "capital gain", "ltcg", "stcg", "टैक्स", "કર"),
        "Income Tax Basics (India):\n"
        "• New tax regime offers lower slab rates with fewer deductions; Old regime lets you claim deductions like 80C (EPF/PPF/ELSS), 80D (health insurance), and HRA.\n"
        "• Equity gains held under 12 months are short-term (STCG); over 12 months are long-term (LTCG).\n"
        "• Always verify current financial-year slab limits on the official Income Tax portal (incometax.gov.in) before filing.",
    ),
    (
        ("fd", "fixed deposit", "rd", "ppf", "epf", "nps", "savings account", "safe investment"),
        "Safe Savings & Fixed Income:\n"
        "• FD / RD: Predictable fixed returns; interest is taxable at your slab rate. DICGC insures bank deposits up to ₹5 lakh per depositor per bank.\n"
        "• PPF / EPF / NPS: Long-term retirement-oriented instruments with compounding and tax advantages under eligible regimes.\n"
        "• Compare FD maturity vs SIP in /calculators.",
    ),
    (
        ("stock", "share", "nse", "bse", "pe ratio", "dividend", "market cap", "equity", "portfolio", "nifty", "sensex"),
        "Stock Market Basics:\n"
        "• Buying a share means owning a small slice of a business. Prices reflect earnings, growth expectations, interest rates, and sentiment.\n"
        "• Before researching any company, check revenue/profit trend, debt, P/E ratio vs peers, and cash flow — never rely on tips or hype.\n"
        "• Explore companies in /markets and practice risk-free with virtual money in /portfolio (paper trading).",
    ),
    (
        ("ipo", "listing", "gmp", "grey market"),
        "IPO Basics:\n"
        "• An IPO (Initial Public Offering) is when a private company first sells shares to the public.\n"
        "• Read the RHP (Red Herring Prospectus) for revenue, profitability, debt, and valuation — grey market premiums (GMP) are unofficial and volatile.\n"
        "• Never apply to an IPO based purely on social-media hype or 'guaranteed listing gain' messages.",
    ),
    (
        ("budget", "saving", "save money", "emergency fund", "50-30-20", "debt", "credit card", "cibil", "credit score"),
        "Budgeting, Emergency Fund & Credit Score:\n"
        "• Simple rule of thumb (50-30-20): ~50% needs, ~30% wants, ~20% savings/investing.\n"
        "• Emergency fund: Keep 3–6 months of essential expenses in liquid, low-risk savings before investing aggressively.\n"
        "• Credit score (CIBIL): Pay full credit card bills on time (avoid only paying minimum due) and keep card utilization under 30%.",
    ),
    (
        ("insurance", "term", "health insurance", "mediclaim", "lic"),
        "Insurance Basics:\n"
        "• Separate insurance from investing: pure term life insurance protects dependents if they rely on your income; health insurance protects savings against medical bills.\n"
        "• Check waiting periods, sub-limits, room-rent caps, and claim settlement ratio before choosing a policy.",
    ),
    (
        ("gold", "silver", "sgb", "etf", "rupee", "usd", "forex", "dollar"),
        "Gold & Rupee Basics:\n"
        "• Gold often acts as a diversification hedge against inflation or currency weakness, though it produces no cash flow or dividend.\n"
        "• A weaker rupee (higher USD/INR) makes imports like crude oil/electronics costlier, while helping exporters such as IT or diamond/textile businesses.",
    ),
    (
        ("compound", "compounding", "rule of 72", "formula", "return"),
        "Compounding & Rule of 72:\n"
        "• Compounding means earning returns on both your original money and your past returns.\n"
        "• Quick Rule of 72: divide 72 by the annual return % to estimate years to double (e.g., at 12% per year, money doubles in roughly 6 years).\n"
        "• Try asking \"Rule of 72 at 10%\" or \"SIP 5000 for 10 years at 12%\".",
    ),
    (
        ("surat", "diamond", "textile", "msme", "tariff", "export"),
        "Surat & MSME Economy:\n"
        "• Surat's economy is heavily tied to diamond cutting/polishing, synthetic textiles, and export demand.\n"
        "• Changes in global demand, tariffs, USD/INR exchange rate, and crude/polyester input costs can affect local margins and employment.\n"
        "• Browse Surat-tagged scenarios inside /news.",
    ),
]


def _extract_symbol(text: str) -> Optional[str]:
    match = _SYMBOL_REGEX.search(text or "")
    if not match:
        return None
    sym = match.group(1)
    return sym if sym.endswith(".NS") else f"{sym}.NS"


def _is_news_query(text: str) -> bool:
    low = (text or "").lower()
    return any(w in low for w in _NEWS_INTENT_WORDS)


def _explicitly_references_article(text: str, article_id: Optional[str]) -> bool:
    low = (text or "").lower()
    if any(w in low for w in _ARTICLE_REF_WORDS):
        return True
    if article_id and str(article_id) in low:
        return True
    return False


def _is_greeting(text: str) -> bool:
    low = re.sub(r"[^a-z\s]", "", (text or "").lower()).strip()
    return low in {
        "hi", "hello", "hey", "hii", "hlo", "namaste", "good morning",
        "good afternoon", "good evening", "help", "what can you do", "who are you",
    }


def _looks_like_scam_check(text: str) -> bool:
    low = (text or "").lower()
    return any(k in low for k in _SCAM_CHECK_TRIGGERS)


def _parse_amount(num_str: str, unit: Optional[str]) -> float:
    val = float(num_str.replace(",", ""))
    u = (unit or "").lower()
    if u in {"l", "lakh", "lakhs", "lac", "lacs"}:
        return val * 100000.0
    if u in {"cr", "crore", "crores"}:
        return val * 10000000.0
    if u == "k":
        return val * 1000.0
    return val


def _try_inline_calculator(text: str) -> Optional[str]:
    """Compute exact EMI, SIP, or Rule-of-72 inline for natural developer-free chat queries."""
    low = (text or "").lower()

    # 1. Rule of 72
    if "rule of 72" in low or "double my money" in low or "years to double" in low:
        m = re.search(r"(\d+(?:\.\d+)?)\s*%", low)
        if m:
            rate = float(m.group(1))
            if rate > 0:
                yrs = 72.0 / rate
                return (
                    f"Rule of 72 Estimate at {rate:.2f}% annual return:\n"
                    f"• Approximate time to double your money: {yrs:.1f} years (72 ÷ {rate:g}).\n"
                    "• Note: This is a quick educational approximation, not a guaranteed return."
                )

    # 2. SIP Calculator: e.g., "sip 5000 for 10 years at 12%"
    if "sip" in low:
        amt_m = re.search(r"(?:₹|rs\.?\s*|of\s+|sip\s+)(\d[\d,]*(?:\.\d+)?)\s*(k|l|lakh|lakhs|cr|crore)?", low)
        yr_m = re.search(r"(\d+(?:\.\d+)?)\s*(year|years|yr|yrs)", low)
        rate_m = re.search(r"(\d+(?:\.\d+)?)\s*%", low)
        if amt_m and yr_m:
            monthly = _parse_amount(amt_m.group(1), amt_m.group(2))
            years = float(yr_m.group(1))
            annual_rate = float(rate_m.group(1)) if rate_m else 12.0
            if 100 <= monthly <= 5000000 and 1 <= years <= 50 and 0 < annual_rate <= 40:
                months = int(round(years * 12))
                r = (annual_rate / 100.0) / 12.0
                fv = monthly * (((1 + r) ** months - 1) / r) * (1 + r)
                invested = monthly * months
                gain = fv - invested
                return (
                    f"SIP Projection ({format_inr(monthly)}/month • {years:g} yrs • {annual_rate:g}% p.a. assumed):\n"
                    f"• Total Invested: {format_inr(invested)}\n"
                    f"• Estimated Wealth Gain: {format_inr(gain)}\n"
                    f"• Projected Value: {format_inr(fv)}\n\n"
                    "Note: Mutual fund returns are market-linked and not guaranteed. Try /calculators for full charts."
                )

    # 3. EMI Calculator: e.g., "emi 500000 at 8.5% for 60 months" or "emi 5 lakh 9% 5 years"
    if "emi" in low:
        amt_m = re.search(r"(?:₹|rs\.?\s*|of\s+|for\s+|emi\s+)(\d[\d,]*(?:\.\d+)?)\s*(k|l|lakh|lakhs|lac|cr|crore)?", low)
        rate_m = re.search(r"(\d+(?:\.\d+)?)\s*%", low)
        dur_m = re.search(r"(\d+(?:\.\d+)?)\s*(month|months|mo|year|years|yr|yrs)", low)
        if amt_m and dur_m:
            principal = _parse_amount(amt_m.group(1), amt_m.group(2))
            dur_val = float(dur_m.group(1))
            months = int(round(dur_val * 12)) if dur_m.group(2).startswith("y") else int(round(dur_val))
            annual_rate = float(rate_m.group(1)) if rate_m else 8.5
            if 1000 <= principal <= 500000000 and 1 <= months <= 480 and 0.1 <= annual_rate <= 40:
                r = (annual_rate / 100.0) / 12.0
                emi = principal * r * ((1 + r) ** months) / (((1 + r) ** months) - 1)
                total = emi * months
                interest = total - principal
                return (
                    f"Loan EMI Breakdown ({format_inr(principal)} • {annual_rate:g}% p.a. • {months} months):\n"
                    f"• Monthly EMI: {format_inr(emi)}\n"
                    f"• Total Interest Payable: {format_inr(interest)}\n"
                    f"• Total Repayment: {format_inr(total)}\n\n"
                    "Compare rate-hike impact (+0.25%) anytime in /calculators."
                )

    return None


def _detect_news_topic_filter(text: str) -> Optional[str]:
    low = (text or "").lower()
    mapping = [
        (("rbi", "repo", "rate", "mpc"), "interest_rates"),
        (("gold", "silver", "crude", "oil", "petrol"), "commodities"),
        (("ipo", "listing"), "ipo"),
        (("inflation", "cpi"), "inflation"),
        (("tax", "gst", "itr"), "taxation"),
        (("rupee", "usd", "forex", "dollar"), "currency"),
        (("mutual fund", "sip"), "mutual_funds"),
        (("bank", "hdfc", "icici", "sbi", "loan"), "banking"),
        (("scam", "fraud", "cyber", "upi"), "financial_safety"),
        (("stock", "nifty", "sensex", "market", "share"), "stock_market"),
    ]
    for keys, topic in mapping:
        if any(k in low for k in keys):
            return topic
    return None


async def _build_news_digest(db: Session, text: str, lang: str, limit: int = 5) -> Tuple[str, List[Dict[str, Any]], List[str]]:
    topic_filter = _detect_news_topic_filter(text)
    sources: List[Dict[str, Any]] = []
    chunks: List[str] = []

    # 1. Prefer REAL-TIME live RSS news first (free, zero API key!)
    try:
        live = await get_live_news(language=lang, topic=topic_filter, limit=limit)
        if not live.get("items") and topic_filter:
            live = await get_live_news(language=lang, limit=limit)
        if live.get("is_live") and live.get("items"):
            topic_label = f" — {topic_filter.replace('_', ' ').title()}" if topic_filter else ""
            lines = [f"Latest LIVE Indian Financial Headlines{topic_label}:"]
            for idx, item in enumerate(live["items"][:limit], start=1):
                src_name = item["source"]["name"]
                sent = item.get("sentiment", "neutral").title()
                lines.append(f"{idx}. {item['title']} — {src_name} [{sent}]")
                sources.append(
                    {
                        "title": f"{item['title']} ({src_name})",
                        "url": item["canonical_url"],
                        "type": "live_rss",
                    }
                )
                chunks.append(f"LIVE: {item['title']} ({src_name}) — {item['excerpt'][:200]}")
            lines.append("")
            lines.append("Source: Live free RSS feeds (Economic Times, Livemint, RBI, Google News). Open /news for full live feed & explainers.")
            return "\n".join(lines), sources, chunks
    except Exception:
        pass

    # 2. Fallback to DB approved articles if RSS unreachable
    articles = (
        db.query(Article)
        .options(joinedload(Article.source), selectinload(Article.topics), selectinload(Article.entities))
        .filter(Article.moderation_status == "approved")
        .order_by(desc(Article.published_at), desc(Article.trending_score))
        .limit(limit)
        .all()
    )
    if not articles:
        return (
            "No live or cached news stories are available right now. Open /news and click 'Refresh Live News' to retry.",
            [],
            [],
        )

    lines = ["Here are the cached SmartMoney stories (live feeds temporarily unreachable):"]
    for idx, a in enumerate(articles, start=1):
        loc = localize_article(a, lang)
        demo_tag = " [DEMO]" if (a.is_demo and "[DEMO]" not in (loc["title"] or "").upper()) else ""
        lines.append(f"{idx}. {loc['title']}{demo_tag} ({a.primary_topic.replace('_', ' ')}) — /news/{a.id}")
        sources.append(
            {
                "title": loc["title"],
                "url": a.canonical_url,
                "type": "demo_article" if a.is_demo else "article",
                "article_id": a.id,
            }
        )
        chunks.append(f"#{a.id}: {loc['title']} — {loc['excerpt']}")
    return "\n".join(lines), sources, chunks


def _match_finance_topic(text: str) -> Optional[str]:
    low = (text or "").lower()
    for keywords, answer in _FINANCE_TOPICS:
        if any(k in low for k in keywords):
            return answer
    return None


def _search_articles_by_query(db: Session, query: str, lang: str, limit: int = 3) -> List[Article]:
    tokens = [
        t for t in re.findall(r"[a-zA-Z]{4,}", (query or "").lower())
        if t not in {
            "what", "when", "where", "which", "about", "give", "tell", "show", "explain",
            "today", "todays", "news", "latest", "with", "that", "this", "from", "your",
            "does", "have", "please", "help",
        }
    ]
    if not tokens:
        return []
    approved = (
        db.query(Article)
        .options(joinedload(Article.source), selectinload(Article.topics), selectinload(Article.entities))
        .filter(Article.moderation_status == "approved")
        .order_by(desc(Article.trending_score), desc(Article.published_at))
        .limit(30)
        .all()
    )
    scored: List[Tuple[int, Article]] = []
    for a in approved:
        hay = f"{a.title} {a.excerpt} {a.primary_topic} {a.category_slug}".lower()
        score = sum(1 for tok in tokens if tok in hay)
        if score > 0:
            scored.append((score, a))
    scored.sort(key=lambda pair: pair[0], reverse=True)
    return [pair[1] for pair in scored[:limit]]


async def handle_chat_message(
    db: Session,
    *,
    user_id: int,
    message: str,
    language: str = "en",
    session_id: Optional[int] = None,
    context_type: Optional[str] = None,
    context_id: Optional[str] = None,
    save_history: bool = True,
    authorization: Optional[str] = None,
) -> Dict[str, Any]:
    lang = normalize_language(language)
    clean_msg = (message or "").strip()
    sources: List[Dict[str, Any]] = []
    context_chunks: List[str] = []

    news_intent = _is_news_query(clean_msg)
    explicit_article_ref = _explicitly_references_article(clean_msg, context_id)
    inline_calc = _try_inline_calculator(clean_msg)
    scam_intent = _looks_like_scam_check(clean_msg)

    # Session verification (user isolation! Never create a session for scam pastes!)
    session: Optional[ChatSession] = None
    if session_id is not None and not scam_intent:
        session = (
            db.query(ChatSession)
            .filter(ChatSession.id == session_id, ChatSession.user_id == user_id)
            .first()
        )
        if session is None:
            from backend.schemas.common import AppError
            raise AppError("NOT_FOUND", "Chat session not found for this user.", 404)
        context_type = context_type or session.context_type
        context_id = context_id or session.context_id
    elif save_history and not scam_intent:
        session = ChatSession(
            user_id=user_id,
            title=clean_msg[:72] or "New SmartMoney Chat",
            context_type=context_type,
            context_id=context_id,
            language=lang,
            history_opt_in=True,
        )
        db.add(session)
        db.flush()

    # Load article context only when relevant
    article: Optional[Article] = None
    use_article_as_primary = False
    if context_type == "article" and context_id and str(context_id).isdigit():
        if explicit_article_ref or (not news_intent and not inline_calc and not scam_intent and not _is_greeting(clean_msg) and _match_finance_topic(clean_msg) is None):
            article = (
                db.query(Article)
                .options(joinedload(Article.source), selectinload(Article.topics), selectinload(Article.entities))
                .filter(Article.id == int(context_id), Article.moderation_status == "approved")
                .first()
            )
            if article:
                facts = build_article_facts(article, lang)
                context_chunks.append(
                    f"Article #{article.id}: {facts['title']}\nVerified facts: {facts['verified_facts']}\nNumbers: {facts['key_numbers']}"
                )
                sources.append(
                    {
                        "title": facts["title"],
                        "url": article.canonical_url,
                        "type": "demo_article" if article.is_demo else "article",
                        "article_id": article.id,
                    }
                )
                use_article_as_primary = explicit_article_ref

    # Inline stock lookup via Member 3 (never invent live quotes)
    sym = _extract_symbol(clean_msg.upper())
    stock_note = ""
    stock_summary = ""
    if sym and not scam_intent:
        stock_res = await fetch_stock_facts(sym, authorization=authorization)
        if stock_res["available"] and stock_res["data"]:
            d = stock_res["data"]
            context_chunks.append(f"Member 3 Stock Data ({sym}): {d}")
            sources.append({"title": f"Market data: {sym}", "type": "member3-market", "url": f"/stocks/{sym}"})
            name = d.get("name") or d.get("company_name") or sym
            price = d.get("last_price") or d.get("price")
            change = d.get("change_pct") or d.get("day_change_pct")
            price_str = f"₹{price}" if price is not None else "N/A"
            chg_str = f" ({change}%)" if change is not None else ""
            stock_summary = f"Market data for {name} ({sym}): Last price {price_str}{chg_str} [demo/offline dataset]. Open /stocks/{sym} for charts, fundamentals, and news."
        else:
            stock_note = (
                f"\nNote: Market facts for {sym} could not be reached from Member 3 (:8002), "
                "so no live stock price is quoted."
            )

    # Build grounded FREE developer assistant response
    topic_answer = _match_finance_topic(clean_msg)
    if scam_intent:
        scam_res = await analyze_scam_text(
            db,
            raw_text=clean_msg,
            channel="other",
            language=lang,
            use_ai_explanation=False,
            user_id=user_id,
        )
        lines = [
            f"Safety Check Result: {scam_res['severity'].upper()} risk ({scam_res['risk_score']}/100)",
            scam_res["summary"],
        ]
        if scam_res.get("matches"):
            lines.append("\nWarning Signals Found:")
            for m in scam_res["matches"][:4]:
                lines.append(f"• {m['title']}: {m['explanation']}")
        if scam_res.get("redactions_applied"):
            lines.append(f"\nPrivacy: Redacted sensitive items ({', '.join(scam_res['redactions_applied'])}). Raw message NOT stored.")
        lines.append("\nNext Steps: Never click unknown links or share OTP/UPI PIN. Report fraud at 1930 or cybercrime.gov.in. Open /scam-detector for the full analyzer.")
        fallback_answer = "\n".join(lines)
        sources.append({"title": "National Cyber Crime Portal (1930)", "url": "https://cybercrime.gov.in/", "type": "official"})
    elif inline_calc:
        fallback_answer = inline_calc
        context_chunks.append(inline_calc)
    elif news_intent:
        news_text, news_sources, news_chunks = await _build_news_digest(db, clean_msg, lang, limit=5)
        context_chunks.extend(news_chunks)
        for s in news_sources:
            if s not in sources:
                sources.append(s)
        fallback_answer = news_text + stock_note
    elif stock_summary:
        fallback_answer = (
            f"{stock_summary}\n\n"
            "Educational note: Always verify fundamentals, debt, and risk before investing; this is not a buy/sell recommendation."
        )
    elif use_article_as_primary and article is not None:
        loc = localize_article(article, lang)
        fallback_answer = (
            f"Based on Article #{article.id} ({loc['title']}): {loc['excerpt']}"
            f"{stock_note}\n\n"
            "Educational note: Verified facts are kept separate from hypotheses, and this is not a buy/sell recommendation. "
            f"Explore /learn/{article.primary_topic} or /quiz/{article.primary_topic}?article_id={article.id}."
        )
    elif _is_greeting(clean_msg):
        fallback_answer = (
            "Hello! I'm Ask SmartMoney — your free live-grounded financial assistant.\n\n"
            "Try asking me:\n"
            "• \"Today's latest news\" or \"RBI news\" (live RSS feed)\n"
            "• \"SIP 5000 for 10 years at 12%\" or \"EMI 500000 at 8.5% for 60 months\"\n"
            "• Paste any suspicious OTP / KYC / Telegram message to check for scams\n"
            "• \"Tell me about RELIANCE.NS\" or \"TCS\"\n"
            "• Personal finance topics: mutual funds, repo rate, inflation, tax regimes, FD/PPF, IPOs, CIBIL, insurance, gold\n\n"
            "Zero paid API key required. I never invent live quotes or give buy/sell advice."
        )
    elif topic_answer:
        matched_articles = _search_articles_by_query(db, clean_msg, lang, limit=2)
        extra = ""
        if matched_articles:
            links = []
            for ma in matched_articles:
                loc = localize_article(ma, lang)
                links.append(f"• {loc['title']} (/news/{ma.id})")
                sources.append({"title": loc["title"], "url": ma.canonical_url, "type": "demo_article" if ma.is_demo else "article", "article_id": ma.id})
            extra = "\n\nRelated stories in SmartMoney:\n" + "\n".join(links)
        fallback_answer = f"{topic_answer}{stock_note}{extra}"
    else:
        matched_articles = _search_articles_by_query(db, clean_msg, lang, limit=3)
        if matched_articles:
            lines = [f"Here is what I found in SmartMoney for \"{clean_msg[:80]}\":"]
            for ma in matched_articles:
                loc = localize_article(ma, lang)
                lines.append(f"• {loc['title']}: {loc['excerpt'][:140]}... (/news/{ma.id})")
                sources.append({"title": loc["title"], "url": ma.canonical_url, "type": "demo_article" if ma.is_demo else "article", "article_id": ma.id})
            lines.append(
                "\nMode: Free Live-Grounded Assistant (no paid API key). "
                "Add a free GEMINI_API_KEY or GROQ_API_KEY in member2-ai/.env anytime to enable full open-ended LLM answers."
            )
            fallback_answer = "\n".join(lines) + stock_note
        else:
            fallback_answer = (
                "I'm running in Free Live-Grounded Mode (no paid API key required). Here's what I can answer instantly:\n"
                "• Live news: \"today's news\", \"RBI news\", \"gold news\", \"IPO news\"\n"
                "• Inline calculators: \"SIP 5000 for 10 years at 12%\", \"EMI 500000 at 8.5% for 60 months\", \"Rule of 72 at 10%\"\n"
                "• Scam safety: paste any suspicious SMS/WhatsApp/Telegram message\n"
                "• Stocks: \"RELIANCE.NS\", \"TCS\", \"INFY\", \"HDFCBANK\"\n"
                "• Topics: mutual funds, repo rate, inflation, tax, FD/PPF, CIBIL, insurance, budgeting, Surat economy\n\n"
                f"For open-ended answers on \"{clean_msg[:60]}\", add a free Gemini (aistudio.google.com) or Groq (console.groq.com) key in member2-ai/.env."
                f"{stock_note}"
            )

    system_instruction = (
        "You are Ask SmartMoney, a helpful general Indian financial literacy assistant. "
        "Answer the user's question directly and concisely in plain text (no HTML). "
        "Do not lock yourself to a single article unless the user asks about it. "
        "Never invent live stock prices or guaranteed returns, and never recommend buying or selling. "
        f"Respond in language code: {lang}."
    )
    untrusted_context = (
        "\n\n".join(context_chunks)
        + f"\n\nUser question: {clean_msg}"
        + (f"\nSystem availability note: {stock_note}" if stock_note else "")
    )

    answer_text, provider, model_name, is_fallback = await generate_chat_reply_with_fallback(
        db,
        language=lang,
        system_instruction=system_instruction,
        untrusted_context=untrusted_context,
        user_id=user_id,
        fallback_text=fallback_answer,
    )

    # Note: Do NOT persist raw text when the message looks like a scam paste (strict privacy rule!)
    should_persist = bool(save_history and session is not None and not scam_intent)
    user_msg_id = None
    assistant_msg_id = None
    if should_persist:
        now = datetime.now(timezone.utc).replace(tzinfo=None)
        u_msg = ChatMessage(
            session_id=session.id,
            user_id=user_id,
            role="user",
            content=clean_msg,
            language=lang,
            provider="user",
        )
        a_msg = ChatMessage(
            session_id=session.id,
            user_id=user_id,
            role="assistant",
            content=answer_text,
            sources_json=sources,
            language=lang,
            provider=provider,
        )
        db.add_all([u_msg, a_msg])
        session.updated_at = now
        db.commit()
        user_msg_id = u_msg.id
        assistant_msg_id = a_msg.id
    elif save_history and session is not None and scam_intent:
        # Clean up empty session if this was a scam check paste (never store raw message!)
        db.rollback()

    display_provider = "smartmoney_free_assistant" if provider == "template" else provider
    return {
        "session_id": session.id if should_persist else None,
        "user_message_id": user_msg_id,
        "message_id": assistant_msg_id,
        "answer": answer_text,
        "sources": sources,
        "language": lang,
        "provider": display_provider,
        "model_name": model_name,
        "is_fallback": is_fallback,
        "saved_to_history": should_persist,
    }
