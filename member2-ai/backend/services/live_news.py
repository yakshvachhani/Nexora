"""Free Real-Time Indian Financial News Aggregator (Zero API Key Required).

Sources (all public, free, verified reachable RSS feeds):
- Economic Times Markets RSS
- Livemint Markets RSS
- Livemint Money / Personal Finance RSS
- RBI Official Press Releases RSS
- Google News India Finance RSS (supports en / hi / gu!)

Reliability & Security:
- Parallel async fetches with tight per-feed timeouts so one slow feed never blocks.
- In-memory TTL cache (5 minutes) for blazing-fast (<50ms) API responses.
- Strict plain-text HTML stripping; never executes or renders raw HTML.
- Deduplicates by canonical URL hash and normalized title signature.
- Transparent sentiment hint clearly marked as heuristic (not investment advice).
"""

from __future__ import annotations

import asyncio
import hashlib
import logging
import re
import time
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from typing import Any, Dict, List, Optional, Tuple
from urllib.parse import urlparse

import feedparser
import httpx

from backend.utils.constants import normalize_language, normalize_topic
from backend.utils.security import is_safe_http_url, sanitize_untrusted_text

logger = logging.getLogger(__name__)

CACHE_TTL_SECONDS = 300  # 5 minutes
FEED_TIMEOUT_SECONDS = 7.5
HEADERS = {
    "User-Agent": "Mozilla/5.0 (compatible; SmartMoneyReader/1.0; +http://localhost:8000)",
    "Accept": "application/rss+xml, application/xml, text/xml, */*",
}

LIVE_FEEDS: Dict[str, List[Dict[str, str]]] = {
    "en": [
        {
            "slug": "et_markets",
            "name": "Economic Times Markets",
            "source_type": "live_rss",
            "trust_tier": "major_publication",
            "category_slug": "markets",
            "url": "https://economictimes.indiatimes.com/markets/rssfeeds/1977021501.cms",
        },
        {
            "slug": "livemint_markets",
            "name": "Livemint Markets",
            "source_type": "live_rss",
            "trust_tier": "major_publication",
            "category_slug": "markets",
            "url": "https://www.livemint.com/rss/markets",
        },
        {
            "slug": "livemint_money",
            "name": "Livemint Money",
            "source_type": "live_rss",
            "trust_tier": "major_publication",
            "category_slug": "personal_finance",
            "url": "https://www.livemint.com/rss/money",
        },
        {
            "slug": "rbi_official",
            "name": "RBI Press Releases",
            "source_type": "official",
            "trust_tier": "official",
            "category_slug": "rbi_policy",
            "url": "https://www.rbi.org.in/pressreleases_rss.xml",
        },
        {
            "slug": "gnews_india_finance",
            "name": "Google News India Finance",
            "source_type": "live_rss",
            "trust_tier": "aggregator",
            "category_slug": "economy",
            "url": "https://news.google.com/rss/search?q=India+stock+market+OR+RBI+OR+SEBI+OR+inflation+finance&hl=en-IN&gl=IN&ceid=IN:en",
        },
    ],
    "hi": [
        {
            "slug": "gnews_india_finance_hi",
            "name": "Google News India Finance (HI)",
            "source_type": "live_rss",
            "trust_tier": "aggregator",
            "category_slug": "economy",
            "url": "https://news.google.com/rss/search?q=शेयर+बाजार+OR+RBI+OR+महंगाई+OR+निवेश&hl=hi&gl=IN&ceid=IN:hi",
        },
        {
            "slug": "et_markets_hi_ref",
            "name": "Economic Times Markets",
            "source_type": "live_rss",
            "trust_tier": "major_publication",
            "category_slug": "markets",
            "url": "https://economictimes.indiatimes.com/markets/rssfeeds/1977021501.cms",
        },
        {
            "slug": "rbi_official",
            "name": "RBI Press Releases",
            "source_type": "official",
            "trust_tier": "official",
            "category_slug": "rbi_policy",
            "url": "https://www.rbi.org.in/pressreleases_rss.xml",
        },
    ],
    "gu": [
        {
            "slug": "gnews_india_finance_gu",
            "name": "Google News India Finance (GU)",
            "source_type": "live_rss",
            "trust_tier": "aggregator",
            "category_slug": "economy",
            "url": "https://news.google.com/rss/search?q=શેરબજાર+OR+RBI+OR+મોંઘવારી+OR+નાણાં&hl=gu&gl=IN&ceid=IN:gu",
        },
        {
            "slug": "et_markets_gu_ref",
            "name": "Economic Times Markets",
            "source_type": "live_rss",
            "trust_tier": "major_publication",
            "category_slug": "markets",
            "url": "https://economictimes.indiatimes.com/markets/rssfeeds/1977021501.cms",
        },
        {
            "slug": "rbi_official",
            "name": "RBI Press Releases",
            "source_type": "official",
            "trust_tier": "official",
            "category_slug": "rbi_policy",
            "url": "https://www.rbi.org.in/pressreleases_rss.xml",
        },
    ],
}

# In-memory cache keyed by language code: {lang: (fetched_monotonic, fetched_iso, items, feed_status)}
_live_cache: Dict[str, Tuple[float, str, List[Dict[str, Any]], List[Dict[str, Any]]]] = {}
_refresh_lock = asyncio.Lock()

_POSITIVE_WORDS = (
    "rally", "surge", "gain", "gains", "high", "bull", "bullish", "jump", "soar",
    "profit", "growth", "rise", "rises", "beats", "boost", "strong", "record",
    "upgrade", "outperform", "dividend", "expansion", "positive", "recovery",
    "तेजी", "बढ़त", "मुनाफा", "તેજી", "વધારો", "નફો",
)
_NEGATIVE_WORDS = (
    "fall", "falls", "drop", "drops", "slump", "crash", "bear", "bearish", "loss",
    "decline", "plunge", "tumble", "selloff", "sell-off", "cut", "cuts", "fear",
    "warning", "scam", "fraud", "penalty", "fine", "default", "weak", "deficit",
    "inflation spike", "downgrade", "negative", "risk",
    "गिरावट", "नुकसान", "धोखाधड़ी", "ઘટાડો", "નુકસાન", "છેતરપિંડી",
)

_TOPIC_KEYWORDS: List[Tuple[Tuple[str, ...], str]] = [
    (("repo", "interest rate", "monetary policy", "mpc", "rate hike", "rate cut", "yield", "bond"), "interest_rates"),
    (("inflation", "cpi", "wpi", "food price", "retail price", "महंगाई", "મોંઘવારી"), "inflation"),
    (("ipo", "listing", "drhp", "rhp", "allotment", "sme ipo"), "ipo"),
    (("mutual fund", "sip", "amfi", "etf", "index fund", "nav", "aum"), "mutual_funds"),
    (("rupee", "usd/inr", "inr", "dollar", "forex", "currency", "exchange rate"), "currency"),
    (("crude", "brent", "oil", "gold", "silver", "commodity", "petrol", "diesel", "metal"), "commodities"),
    (("tax", "gst", "itr", "income tax", "tds", "ltcg", "stcg", "budget", "fiscal"), "taxation"),
    (("scam", "fraud", "phishing", "cyber", "upi fraud", "arrest", "ponzi", "money laundering", "cheat"), "financial_safety"),
    (("rbi", "bank", "hdfc", "icici", "sbi", "nbfc", "loan", "emi", "deposit", "credit", "fd ", "press release"), "banking"),
    (("tariff", "fed", "fomc", "trump", "china", "us market", "global", "nasdaq", "dow", "s&p"), "global_economy"),
    (("epf", "ppf", "nps", "pension", "retirement", "provident"), "retirement"),
    (("nifty", "sensex", "stock", "share", "equity", "sebi", "bse", "nse", "market", "earnings", "q1", "q2", "q3", "q4", "fii", "dii", "शेयर", "શેર"), "stock_market"),
]

_TERM_DEFINITIONS: Dict[str, str] = {
    "repo rate": "The short-term interest rate at which the RBI lends money to commercial banks.",
    "nifty": "India's benchmark stock index tracking 50 large NSE-listed companies.",
    "sensex": "BSE's benchmark index tracking 30 major Indian listed companies.",
    "sebi": "Securities and Exchange Board of India — the regulator for Indian stock markets and mutual funds.",
    "rbi": "Reserve Bank of India — India's central bank overseeing currency, rates, and banking.",
    "ipo": "Initial Public Offering — when a private company first sells shares to the public.",
    "sip": "Systematic Investment Plan — investing a fixed sum regularly into a mutual fund.",
    "cpi": "Consumer Price Index — measures retail inflation for a basket of household goods.",
    "fii": "Foreign Institutional Investors — overseas funds investing in Indian stocks or bonds.",
    "dii": "Domestic Institutional Investors — Indian mutual funds, insurers, and pension funds.",
    "ebitda": "Earnings Before Interest, Taxes, Depreciation, and Amortization — operating cash profit proxy.",
    "bond yield": "The effective annual return earned by holding a bond at its current market price.",
    "rupee": "INR, India's official currency; a weaker rupee raises import costs like crude oil.",
    "tariff": "A tax imposed by a government on imported or exported goods.",
    "emi": "Equated Monthly Installment — fixed monthly repayment on a loan.",
    "gst": "Goods and Services Tax — India's unified indirect tax on supply of goods and services.",
    "mclr": "Marginal Cost of Funds-based Lending Rate used by banks to price floating loans.",
    "gdp": "Gross Domestic Product — total value of goods and services produced in an economy.",
}


def _strip_html(raw: str) -> str:
    text = re.sub(r"<script.*?</script>", " ", raw or "", flags=re.DOTALL | re.IGNORECASE)
    text = re.sub(r"<style.*?</style>", " ", text, flags=re.DOTALL | re.IGNORECASE)
    text = re.sub(r"<[^>]+>", " ", text)
    # Basic HTML entity decoding
    text = (
        text.replace("&amp;", "&")
        .replace("&lt;", "<")
        .replace("&gt;", ">")
        .replace("&quot;", '"')
        .replace("&#39;", "'")
        .replace("&nbsp;", " ")
        .replace("&#x20b9;", "₹")
    )
    return sanitize_untrusted_text(text, max_chars=700)


def _extract_publisher_from_gnews(title: str, default_name: str) -> Tuple[str, str]:
    """Google News titles end with ' - Publisher Name'. Split it cleanly."""
    if " - " in title:
        parts = title.rsplit(" - ", 1)
        if len(parts) == 2 and 2 <= len(parts[1].strip()) <= 50:
            return parts[0].strip(), parts[1].strip()
    return title, default_name


def _extract_image_url(entry: Any) -> Optional[str]:
    media_content = getattr(entry, "media_content", None) or []
    for m in media_content:
        if isinstance(m, dict) and is_safe_http_url(m.get("url")):
            return str(m["url"])
    media_thumb = getattr(entry, "media_thumbnail", None) or []
    for m in media_thumb:
        if isinstance(m, dict) and is_safe_http_url(m.get("url")):
            return str(m["url"])
    enclosures = getattr(entry, "enclosures", None) or []
    for e in enclosures:
        if isinstance(e, dict) and "image" in str(e.get("type", "")).lower() and is_safe_http_url(e.get("href")):
            return str(e["href"])
    summary = str(getattr(entry, "summary", "") or "")
    img_match = re.search(r'<img[^>]+src=["\'](https://[^"\']+)["\']', summary, flags=re.IGNORECASE)
    if img_match and is_safe_http_url(img_match.group(1)):
        return img_match.group(1)
    return None


def _parse_published(entry: Any) -> Tuple[str, float]:
    raw = getattr(entry, "published", None) or getattr(entry, "updated", None)
    if raw:
        try:
            dt = parsedate_to_datetime(str(raw))
            if dt.tzinfo is None:
                dt = dt.replace(tzinfo=timezone.utc)
            dt_utc = dt.astimezone(timezone.utc)
            return dt_utc.strftime("%Y-%m-%dT%H:%M:%SZ"), dt_utc.timestamp()
        except Exception:
            pass
    now = datetime.now(timezone.utc)
    return now.strftime("%Y-%m-%dT%H:%M:%SZ"), now.timestamp()


def _infer_topic(title: str, excerpt: str, fallback_category: str) -> str:
    hay = f"{title} {excerpt}".lower()
    for keywords, topic in _TOPIC_KEYWORDS:
        if any(k in hay for k in keywords):
            return topic
    if fallback_category == "rbi_policy":
        return "interest_rates"
    if fallback_category == "personal_finance":
        return "personal_finance"
    return "stock_market"


def _infer_sentiment(title: str, excerpt: str) -> str:
    hay = f"{title} {excerpt}".lower()
    pos = sum(1 for w in _POSITIVE_WORDS if w in hay)
    neg = sum(1 for w in _NEGATIVE_WORDS if w in hay)
    if pos > neg:
        return "positive"
    if neg > pos:
        return "caution"
    return "neutral"


def _title_sig(title: str) -> str:
    words = [w for w in re.findall(r"[a-z0-9]+", (title or "").lower()) if len(w) > 2]
    return " ".join(words[:7]) if words else (title or "").lower()[:60]


async def _fetch_single_feed(client: httpx.AsyncClient, feed: Dict[str, str]) -> Tuple[List[Dict[str, Any]], Dict[str, Any]]:
    started = time.monotonic()
    try:
        resp = await client.get(feed["url"], headers=HEADERS)
        resp.raise_for_status()
        parsed = feedparser.parse(resp.text)
        entries = (parsed.entries or [])[:12]
        items: List[Dict[str, Any]] = []
        for entry in entries:
            link = str(getattr(entry, "link", "") or "").strip()
            raw_title = _strip_html(str(getattr(entry, "title", "") or ""))
            if not raw_title or not is_safe_http_url(link):
                continue

            title = raw_title
            publisher = feed["name"]
            if "google news" in feed["name"].lower():
                title, publisher = _extract_publisher_from_gnews(raw_title, feed["name"])

            raw_summary = str(getattr(entry, "summary", "") or getattr(entry, "description", "") or "")
            excerpt = _strip_html(raw_summary)
            if not excerpt or excerpt.lower() == title.lower():
                excerpt = f"Latest coverage from {publisher}. Click 'Read Original' for full reporting or 'Explain News' for a structured summary."

            pub_iso, pub_ts = _parse_published(entry)
            topic = normalize_topic(_infer_topic(title, excerpt, feed["category_slug"]))
            sentiment = _infer_sentiment(title, excerpt)
            img_url = _extract_image_url(entry)
            item_id = hashlib.sha256(link.encode("utf-8")).hexdigest()[:16]
            domain = urlparse(link).netloc.replace("www.", "")

            items.append(
                {
                    "id": item_id,
                    "is_live": True,
                    "is_demo": False,
                    "title": title[:300],
                    "excerpt": excerpt[:420],
                    "canonical_url": link,
                    "domain": domain,
                    "image_url": img_url,
                    "category_slug": feed["category_slug"],
                    "primary_topic": topic,
                    "sentiment": sentiment,
                    "reading_time_minutes": max(2, min(6, round(len(excerpt.split()) / 120) + 2)),
                    "published_at": pub_iso,
                    "published_ts": pub_ts,
                    "source": {
                        "slug": feed["slug"],
                        "name": publisher,
                        "feed_name": feed["name"],
                        "source_type": feed["source_type"],
                        "trust_tier": feed["trust_tier"],
                    },
                }
            )
        ms = int((time.monotonic() - started) * 1000)
        return items, {"slug": feed["slug"], "name": feed["name"], "status": "ok", "count": len(items), "latency_ms": ms}
    except Exception as exc:
        ms = int((time.monotonic() - started) * 1000)
        logger.warning("Live RSS feed failed (%s): %s", feed["slug"], exc)
        return [], {"slug": feed["slug"], "name": feed["name"], "status": "error", "count": 0, "latency_ms": ms, "error": str(exc)[:100]}


async def get_live_news(
    *,
    language: str = "en",
    topic: Optional[str] = None,
    source_slug: Optional[str] = None,
    search: Optional[str] = None,
    limit: int = 24,
    force_refresh: bool = False,
) -> Dict[str, Any]:
    """Return cached or freshly fetched real-time Indian financial news."""
    lang = normalize_language(language)
    now_mono = time.monotonic()
    cached = _live_cache.get(lang)

    if not cached or force_refresh or (now_mono - cached[0]) > CACHE_TTL_SECONDS:
        async with _refresh_lock:
            cached = _live_cache.get(lang)
            if not cached or force_refresh or (time.monotonic() - cached[0]) > CACHE_TTL_SECONDS:
                feeds = LIVE_FEEDS.get(lang, LIVE_FEEDS["en"])
                async with httpx.AsyncClient(timeout=FEED_TIMEOUT_SECONDS, follow_redirects=True) as client:
                    results = await asyncio.gather(*(_fetch_single_feed(client, f) for f in feeds))
                all_items: List[Dict[str, Any]] = []
                feed_statuses: List[Dict[str, Any]] = []
                seen_urls = set()
                seen_titles = set()
                for items, status in results:
                    feed_statuses.append(status)
                    for it in items:
                        uh = it["id"]
                        tsig = _title_sig(it["title"])
                        if uh in seen_urls or tsig in seen_titles:
                            continue
                        seen_urls.add(uh)
                        seen_titles.add(tsig)
                        all_items.append(it)
                all_items.sort(key=lambda x: x["published_ts"], reverse=True)
                fetched_iso = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
                if all_items or not cached:
                    cached = (time.monotonic(), fetched_iso, all_items, feed_statuses)
                    _live_cache[lang] = cached

    _, fetched_iso, raw_items, feed_statuses = cached
    filtered = raw_items

    if topic and topic.strip():
        norm_t = normalize_topic(topic)
        filtered = [i for i in filtered if i["primary_topic"] == norm_t]
    if source_slug and source_slug.strip():
        ss = source_slug.strip().lower()
        if ss == "official":
            filtered = [i for i in filtered if i["source"]["trust_tier"] == "official"]
        elif ss == "markets":
            filtered = [i for i in filtered if i["category_slug"] == "markets"]
        elif ss == "personal_finance":
            filtered = [i for i in filtered if i["category_slug"] == "personal_finance"]
        else:
            filtered = [i for i in filtered if i["source"]["slug"] == ss]
    if search and search.strip():
        q = search.strip().lower()
        filtered = [
            i for i in filtered
            if q in i["title"].lower()
            or q in i["excerpt"].lower()
            or q in i["source"]["name"].lower()
            or q in i["primary_topic"].replace("_", " ")
        ]

    sliced = [{k: v for k, v in item.items() if k != "published_ts"} for item in filtered[:limit]]
    healthy_feeds = sum(1 for f in feed_statuses if f["status"] == "ok")

    return {
        "items": sliced,
        "total": len(filtered),
        "fetched_at": fetched_iso,
        "cache_ttl_seconds": CACHE_TTL_SECONDS,
        "feeds_ok": healthy_feeds,
        "feeds_total": len(feed_statuses),
        "feeds": feed_statuses,
        "is_live": healthy_feeds > 0,
    }


def extract_live_numbers(text: str) -> List[Dict[str, str]]:
    """Pull key figures (₹, %, pts, crore, bps, $) mentioned in a headline/excerpt."""
    patterns = [
        (r"(?:₹|Rs\.?\s*)[\d,]+(?:\.\d+)?\s*(?:crore|cr|lakh|billion|million)?", "INR Amount"),
        (r"\$[\d,]+(?:\.\d+)?\s*(?:billion|bn|million|mn|trillion)?", "USD Figure"),
        (r"[+-]?\d+(?:\.\d+)?%", "Percentage"),
        (r"\b\d+(?:\.\d+)?\s*bps\b", "Basis Points"),
        (r"\b[\d,]{3,}\s*(?:pts|points)\b", "Index Points"),
    ]
    found: List[Dict[str, str]] = []
    seen = set()
    for pat, label in patterns:
        for m in re.finditer(pat, text or "", flags=re.IGNORECASE):
            val = m.group(0).strip()
            if val.lower() not in seen:
                seen.add(val.lower())
                found.append({"label": label, "value": val})
            if len(found) >= 4:
                return found
    return found


def build_live_article_fallback_explanation(
    *,
    title: str,
    excerpt: str,
    source_name: str,
    topic: str,
    sentiment: str,
) -> Dict[str, Any]:
    """Structured plain-English breakdown for any live RSS article (free, zero API key)."""
    hay = f"{title} {excerpt}".lower()
    terms = [
        {"term": k.upper() if len(k) <= 4 else k.title(), "definition": v}
        for k, v in _TERM_DEFINITIONS.items()
        if k in hay
    ][:5]
    if not terms:
        terms = [
            {"term": topic.replace("_", " ").title(), "definition": "Core financial category covered by this news update."},
            {"term": "Volatility", "definition": "Short-term price swings triggered by new earnings, macro data, or headlines."},
        ]

    topic_label = topic.replace("_", " ").title()
    nums = extract_live_numbers(f"{title}. {excerpt}")

    sentiment_note = {
        "positive": "Headline wording leans positive/constructive, though market reaction can still reverse on valuation or macro cues.",
        "caution": "Headline wording signals caution or downside pressure; verify fundamentals and full context before reacting.",
        "neutral": "Headline wording appears informational/neutral; watch follow-up official filings or numbers for direction.",
    }.get(sentiment, "Review full source reporting for complete context.")

    return {
        "reported_facts": [
            f"Headline published by {source_name}: {title}",
            excerpt[:260] if excerpt else "Summary excerpt provided by the publisher's public RSS feed.",
        ],
        "interpretations": [
            f"Categorized under {topic_label}. {sentiment_note}",
            "Single headlines rarely tell the complete story—compare with earnings, RBI/SEBI releases, or broader index trends.",
        ],
        "hypothetical_scenarios": [
            "For long-term SIP/index investors: short-term news usually causes temporary swings rather than changing 5–10 year goals.",
            "For active watchers: check related company fundamentals in /stocks or run numbers inside /calculators before making decisions.",
        ],
        "what_happened": f"{source_name} reported: \"{title}\". {excerpt}",
        "why_it_matters": f"This update affects the {topic_label} theme. Understanding the difference between immediate headlines and long-term fundamentals helps avoid emotional decisions.",
        "key_numbers": nums or [{"label": "Topic", "value": topic_label}, {"label": "Signal Hint", "value": sentiment.title()}],
        "key_terms": terms,
        "uncertainties": [
            "This automated summary uses only the public headline and RSS excerpt (full licensed article text is on the publisher's site).",
            "Heuristic sentiment hints are informational only and NEVER constitute buy/sell advice.",
        ],
        "follow_up_questions": [
            f"How does {topic_label} affect a beginner investor?",
            f"What are the latest headlines in {topic_label}?",
            "Explain the key terms mentioned in this news.",
        ],
    }
