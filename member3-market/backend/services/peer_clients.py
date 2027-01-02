"""HTTPX clients for Member 2 (AI & News Service) with graceful outage fallbacks.

Rules:
- Never call Gemini or ingest news directly from Member 3.
- For all three AI explanation endpoints send {language, evidence}.
- Expect {summary, observations, possible_factors, uncertainties, sources} inside data.
- Keep factual observations available when Member 2 is unreachable.
- Do not send raw journal notes or user identities to AI endpoints.
"""
from __future__ import annotations

from typing import Any, Optional

import httpx

from backend.config import get_settings
from backend.services.fixtures import DEMO_SOURCE, SHARED_SCENARIO_DATE


def _fallback_company_news(symbol: str) -> dict[str, Any]:
    articles: list[dict[str, Any]] = []
    if symbol in {"HDFCBANK.NS", "ICICIBANK.NS", "SBIN.NS"}:
        articles.append({
            "id": 123,
            "title": "RBI Fictional +25 bps Repo Rate Hike: What It Means for Loans & Bank Stocks",
            "topic": "interest_rates",
            "published_at": f"{SHARED_SCENARIO_DATE.isoformat()}T05:30:00Z",
            "source_name": "SmartMoney Shared Demo Scenario (Member 2 Offline Mock)",
            "source_url": None,
            "summary": "Fictional demonstration story illustrating how a 25 bps policy rate rise can raise EMIs on a ₹5,00,000 / 60-month loan from 8.50% to 8.75% and weigh on rate-sensitive banking stocks.",
            "is_demo": True,
        })
    elif symbol == "TECHM.NS":
        articles.append({
            "id": 9001,
            "title": "Fictional Case Study: Telecom Client Deferral Weighs on Tech Mahindra Demo Session",
            "topic": "stock_market",
            "published_at": "2026-11-12T03:50:00Z",
            "source_name": "SmartMoney Demo Mock (Member 2 Offline)",
            "source_url": None,
            "summary": "Clearly fictional news item paired with the simulated -9.4% decline on 2026-11-12 for Market Detective testing.",
            "is_demo": True,
        })
    elif symbol == "RELIANCE.NS":
        articles.append({
            "id": 9002,
            "title": "Demo Brief: Diversified Conglomerate Tracks Refining, Telecom, and Retail Trends",
            "topic": "stock_market",
            "published_at": "2026-10-21T04:15:00Z",
            "source_name": "SmartMoney Demo Mock (Member 2 Offline)",
            "source_url": None,
            "summary": "Educational placeholder article shown because Member 2 AI & News service is currently unavailable.",
            "is_demo": True,
        })
    return {
        "symbol": symbol,
        "articles": articles,
        "service_status": "fallback_offline",
        "source": DEMO_SOURCE,
        "is_demo": True,
    }


async def fetch_company_news(symbol: str, auth_header: Optional[str] = None) -> dict[str, Any]:
    settings = get_settings()
    url = f"{settings.ai_api_base.rstrip('/')}/news/company/{symbol}"
    headers = {"Authorization": auth_header} if auth_header else {}
    try:
        async with httpx.AsyncClient(timeout=8.0) as client:
            resp = await client.get(url, headers=headers)
        if resp.status_code == 200:
            body = resp.json()
            if body.get("success") and body.get("data") is not None:
                data = body["data"]
                articles = data if isinstance(data, list) else (data.get("articles") or data.get("items") or [])
                return {
                    "symbol": symbol,
                    "articles": articles,
                    "service_status": "live_peer",
                    "source": "Member 2 AI & News Service",
                    "is_demo": bool((body.get("meta") or {}).get("is_demo", False)),
                }
    except (httpx.RequestError, ValueError):
        pass
    return _fallback_company_news(symbol)


def _build_offline_explanation(kind: str, language: str, evidence: dict[str, Any]) -> dict[str, Any]:
    """Deterministic factual-only fallback when Member 2 AI explanation is unavailable."""
    obs: list[str] = []
    factors: list[str] = []
    uncertainties: list[str] = [
        "AI narrative service (Member 2) is currently unreachable; displaying deterministic factual summary only.",
        "Observed price or fundamental relationships do not prove causation.",
    ]
    sources: list[str] = [DEMO_SOURCE]

    if kind == "company":
        sym = evidence.get("symbol", "Company")
        pe = evidence.get("pe_ratio")
        roe = evidence.get("roe_pct")
        de = evidence.get("debt_to_equity")
        rev_g = evidence.get("revenue_growth_pct")
        obs.append(f"{sym}: Sector {evidence.get('sector') or 'N/A'}, market cap ₹{evidence.get('market_cap_cr') or 'N/A'} Cr.")
        if pe is not None:
            obs.append(f"Valuation snapshot: P/E is {pe}x (demo period: {evidence.get('reporting_period', 'TTM')}).")
        if roe is not None:
            obs.append(f"Return on equity (ROE) stands at {roe}%.")
        if de is not None:
            obs.append(f"Debt-to-equity ratio is {de}.")
        else:
            obs.append("Debt-to-equity is not reported/applicable for this company.")
        if rev_g is not None:
            factors.append(f"Recent annual revenue growth figure is {rev_g}%, which investors often compare against sector peers.")
        summary_map = {
            "en": f"Factual overview for {sym}. This deterministic summary uses stored financial figures because the AI explanation service is offline.",
            "hi": f"{sym} का तथ्यात्मक सारांश। AI सेवा उपलब्ध न होने के कारण केवल संग्रहित आंकड़े दिखाए जा रहे हैं।",
            "gu": f"{sym} નો તથ્યાત્મક સારાંશ. AI સેવા ઉપલબ્ધ ન હોવાથી માત્ર સંગ્રહિત આંકડા દર્શાવવામાં આવી રહ્યા છે.",
        }
        return {
            "summary": summary_map.get(language, summary_map["en"]),
            "observations": obs,
            "possible_factors": factors or ["Compare margins, debt, and multi-year cash flow consistency before forming a view."],
            "uncertainties": uncertainties,
            "sources": sources,
            "provider_status": "fallback_deterministic",
        }

    if kind == "market":
        sym = evidence.get("symbol", "Security")
        sr = evidence.get("stock_return_pct")
        br = evidence.get("benchmark_return_pct")
        vr = evidence.get("volume_ratio")
        dt = evidence.get("analysis_date", "")
        obs.append(f"On {dt}, {sym} changed by {sr}% versus benchmark {evidence.get('benchmark_symbol', '^NSEI')} at {br}%.")
        if vr is not None:
            obs.append(f"Trading volume was {vr}x its prior 20-session baseline.")
        for item in (evidence.get("evidence_items") or [])[:3]:
            if item.get("category") in {"verified_event", "supporting_observation"}:
                factors.append(f"[{item.get('label')}] {item.get('title')}")
        uncertainties.append("A chart move alone cannot establish why market participants bought or sold.")
        summary_map = {
            "en": f"Factual movement digest for {sym} on {dt}. Ranked evidence is preserved independently of the AI provider.",
            "hi": f"{dt} को {sym} के मूवमेंट का तथ्यात्मक विवरण। AI सेवा ऑफलाइन होने पर भी प्रमाण क्रम उपलब्ध है।",
            "gu": f"{dt} ના રોજ {sym} ના મૂવમેન્ટનો તથ્યાત્મક સારાંશ. AI સેવા ઓફલાઇન હોય ત્યારે પણ પુરાવા ઉપલબ્ધ છે.",
        }
        return {
            "summary": summary_map.get(language, summary_map["en"]),
            "observations": obs,
            "possible_factors": factors or ["No single verified catalyst was linked to this session in the available dataset."],
            "uncertainties": uncertainties,
            "sources": sources,
            "provider_status": "fallback_deterministic",
        }

    # portfolio (anonymized stats only)
    total_trades = evidence.get("trade_count", 0)
    top_reason = evidence.get("top_reason_category") or "not yet recorded"
    max_conc = evidence.get("max_single_position_pct", 0)
    obs.append(f"Total paper trades analyzed: {total_trades}. Most frequent recorded reason: {top_reason}.")
    obs.append(f"Largest single-holding concentration: {max_conc}% of portfolio equity.")
    if max_conc and float(max_conc) > 35:
        factors.append("Concentration above 35% in one stock increases single-company volatility risk.")
    if evidence.get("fomo_or_social_count", 0) > 0:
        factors.append("One or more trades were tagged social media or FOMO — reviewing checklists beforehand can reduce impulse decisions.")
    summary_map = {
        "en": "Anonymized educational review of your simulated trading patterns. No personal identity or raw journal notes were shared.",
        "hi": "आपके सिम्युलेटेड ट्रेड पैटर्न की गुमनाम शैक्षिक समीक्षा। कोई निजी नोट या पहचान साझा नहीं की गई।",
        "gu": "તમારા સિમ્યુલેટેડ ટ્રેડ પેટર્નની અનામી શૈક્ષણિક સમીક્ષા. કોઈ ખાનગી નોંધ કે ઓળખ શેર કરવામાં આવી નથી.",
    }
    return {
        "summary": summary_map.get(language, summary_map["en"]),
        "observations": obs,
        "possible_factors": factors or ["Keep logging decision reasons consistently to uncover behavioral patterns over time."],
        "uncertainties": uncertainties + ["Educational feedback only — not investment advice or buy/sell guidance."],
        "sources": ["Aggregated Anonymized Paper Ledger Statistics"],
        "provider_status": "fallback_deterministic",
    }


async def request_ai_explanation(
    kind: str,  # company | market | portfolio
    language: str,
    evidence: dict[str, Any],
    auth_header: Optional[str] = None,
) -> dict[str, Any]:
    """Send {language, evidence} to Member 2 POST /explain/{kind} with graceful fallback."""
    if kind not in {"company", "market", "portfolio"}:
        raise ValueError(f"Unsupported explanation kind: {kind}")

    settings = get_settings()
    url = f"{settings.ai_api_base.rstrip('/')}/explain/{kind}"
    headers = {"Content-Type": "application/json"}
    if auth_header:
        headers["Authorization"] = auth_header

    payload = {"language": language, "evidence": evidence}
    try:
        async with httpx.AsyncClient(timeout=10.0) as client:
            resp = await client.post(url, json=payload, headers=headers)
        if resp.status_code == 200:
            body = resp.json()
            data = body.get("data")
            if body.get("success") and isinstance(data, dict) and data.get("summary"):
                return {
                    "summary": data.get("summary"),
                    "observations": list(data.get("observations") or []),
                    "possible_factors": list(data.get("possible_factors") or []),
                    "uncertainties": list(data.get("uncertainties") or []),
                    "sources": list(data.get("sources") or []),
                    "provider_status": "live_ai",
                }
    except (httpx.RequestError, ValueError):
        pass

    return _build_offline_explanation(kind, language, evidence)
