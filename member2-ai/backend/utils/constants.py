"""Shared SmartMoney constants, topic taxonomy, and localization helpers."""

from __future__ import annotations

from typing import Dict, List

SHARED_TOPICS: List[str] = [
    "interest_rates",
    "inflation",
    "banking",
    "stock_market",
    "mutual_funds",
    "currency",
    "commodities",
    "taxation",
    "personal_finance",
    "financial_safety",
    "ipo",
    "retirement",
    "global_economy",
]

TOPIC_ALIAS_MAP: Dict[str, str] = {
    "rbi": "interest_rates",
    "repo": "interest_rates",
    "repo_rate": "interest_rates",
    "monetary_policy": "interest_rates",
    "loans": "interest_rates",
    "cpi": "inflation",
    "prices": "inflation",
    "banks": "banking",
    "nbfc": "banking",
    "sebi": "stock_market",
    "stocks": "stock_market",
    "equities": "stock_market",
    "sensex": "stock_market",
    "nifty": "stock_market",
    "sip": "mutual_funds",
    "rupee": "currency",
    "inr": "currency",
    "usd": "currency",
    "forex": "currency",
    "oil": "commodities",
    "crude": "commodities",
    "gold": "commodities",
    "tax": "taxation",
    "gst": "taxation",
    "income_tax": "taxation",
    "scam": "financial_safety",
    "fraud": "financial_safety",
    "pension": "retirement",
    "epf": "retirement",
    "nps": "retirement",
    "trade": "global_economy",
    "tariff": "global_economy",
    "insurance": "personal_finance",
    "budget": "personal_finance",
}

SUPPORTED_LANGUAGES = {"en", "hi", "gu"}

OFFICIAL_REPORTING_LINKS = [
    {
        "name": "National Cyber Crime Reporting Portal",
        "url": "https://cybercrime.gov.in/",
        "note": "Official Government of India portal for financial cyber fraud reporting (Helpline: 1930).",
    },
    {
        "name": "RBI Sachet Portal",
        "url": "https://sachet.rbi.org.in/",
        "note": "Report unauthorized deposit collection or illegal financial schemes to RBI/regulators.",
    },
    {
        "name": "SEBI SCORES",
        "url": "https://scores.sebi.gov.in/",
        "note": "Official SEBI investor grievance redressal platform for securities market issues.",
    },
    {
        "name": "CERT-In Security Advisories",
        "url": "https://www.cert-in.org.in/",
        "note": "Indian Computer Emergency Response Team phishing and cybersecurity guidance.",
    },
]

PERSPECTIVE_OPTIONS = [
    "profile",
    "education_borrower",
    "home_loan_employee",
    "retired_depositor",
    "business_borrower",
    "banking_investor",
    "student",
    "freelancer",
]


def normalize_topic(raw: str | None) -> str:
    if not raw:
        return "personal_finance"
    key = raw.strip().lower().replace(" ", "_").replace("-", "_")
    if key in SHARED_TOPICS:
        return key
    return TOPIC_ALIAS_MAP.get(key, "personal_finance")


def normalize_language(raw: str | None) -> str:
    if not raw:
        return "en"
    code = raw.strip().lower()[:2]
    return code if code in SUPPORTED_LANGUAGES else "en"


def format_inr(amount: float | int) -> str:
    """Format a number in Indian numbering style, e.g., 100000 -> ₹1,00,000."""
    negative = amount < 0
    val = abs(round(float(amount), 2))
    whole = int(val)
    frac = round(val - whole, 2)
    s = str(whole)
    if len(s) > 3:
        last3 = s[-3:]
        rest = s[:-3]
        groups = []
        while len(rest) > 2:
            groups.insert(0, rest[-2:])
            rest = rest[:-2]
        if rest:
            groups.insert(0, rest)
        formatted = ",".join(groups) + "," + last3
    else:
        formatted = s
    if frac > 0:
        formatted += f"{frac:.2f}"[1:]
    return f"-₹{formatted}" if negative else f"₹{formatted}"
