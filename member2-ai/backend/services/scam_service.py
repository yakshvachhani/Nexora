"""Financial Scam Detector service.

STRICT SAFETY & PRIVACY GUARANTEES:
1. NEVER stores raw submitted text in the database or logs.
2. NEVER opens, pings, or fetches any submitted URL.
3. Redacts sensitive values (OTP, phone, email, PAN, Aadhaar, UPI, account digits)
   BEFORE returning redacted preview or running any optional AI explanation.
4. "No matches" NEVER implies a message is guaranteed safe.
5. Distinguishes benign safety warnings (e.g. "Never share your OTP") from requests.
"""

from __future__ import annotations

import re
from typing import Any, Dict, List, Optional

from sqlalchemy.orm import Session

from backend.models.ai_models import ScamRule
from backend.services.ai_provider import generate_chat_reply_with_fallback
from backend.utils.constants import OFFICIAL_REPORTING_LINKS, normalize_language
from backend.utils.security import redact_sensitive_text

_BENIGN_SAFETY_PATTERN = re.compile(
    r"(?i)\b(never|do\s+not|don'?t)\s+(?:ever\s+)?(share|reveal|give|tell|forward)\b.{0,25}\b(otp|pin|cvv|password|mpin)\b"
)


def _localized_rule_explanation(rule: ScamRule, lang: str) -> str:
    if lang == "hi" and rule.explanation_hi:
        return rule.explanation_hi
    if lang == "gu" and rule.explanation_gu:
        return rule.explanation_gu
    return rule.explanation_en


def _safety_next_steps(lang: str) -> List[str]:
    if lang == "hi":
        return [
            "किसी अनजान लिंक पर क्लिक न करें और न ही OTP/PIN/CVV साझा करें।",
            "बैंक या ब्रोकर से सीधे उनकी आधिकारिक वेबसाइट या ऐप के माध्यम से संपर्क करें।",
            "संदिग्ध संदेश या वित्तीय ठगी की शिकायत तुरंत 1930 या cybercrime.gov.in पर करें।",
        ]
    if lang == "gu":
        return [
            "કોઈ અજાણી લિંક પર ક્લિક ન કરો અને OTP/PIN/CVV ક્યારેય શેર ન કરો.",
            "બેંક કે બ્રોકરનો સીધો તેમની સત્તાવાર વેબસાઇટ અથવા એપ દ્વારા સંપર્ક કરો.",
            "શંકાસ્પદ સંદેશ અથવા નાણાકીય છેતરપિંડીની ફરિયાદ તરત 1930 અથવા cybercrime.gov.in પર કરો.",
        ]
    return [
        "Do not click unfamiliar links, transfer upfront fees, or share OTP/PIN/CVV/passwords.",
        "Verify independently through your bank, broker, or regulator's official website/app.",
        "If money or credentials were compromised, call 1930 immediately and report on cybercrime.gov.in.",
    ]


async def analyze_scam_text(
    db: Session,
    *,
    raw_text: str,
    channel: str,
    language: str,
    use_ai_explanation: bool = False,
    user_id: Optional[int] = None,
) -> Dict[str, Any]:
    lang = normalize_language(language)

    # Immediately redact sensitive details in memory only — raw_text is never persisted or logged
    redacted_text, redactions = redact_sensitive_text(raw_text)

    # Detect whether the message is actually an educational safety warning ("never share OTP")
    is_benign_warning = bool(_BENIGN_SAFETY_PATTERN.search(redacted_text))

    rules = db.query(ScamRule).filter(ScamRule.is_active.is_(True)).all()
    matches: List[Dict[str, Any]] = []
    highlighted_phrases: List[str] = []
    total_score = 0

    for rule in rules:
        # Skip credential_request rule if the text is clearly a benign "never share OTP" advisory
        if rule.category == "credential_request" and is_benign_warning:
            continue
        try:
            pattern = re.compile(rule.pattern_regex)
        except re.error:
            continue
        found = list(pattern.finditer(redacted_text))
        if not found:
            continue
        snippets = []
        for m in found[:3]:
            frag = m.group(0).strip()
            if frag and frag not in snippets:
                snippets.append(frag)
            if frag and frag not in highlighted_phrases:
                highlighted_phrases.append(frag)
        total_score += int(rule.score_weight)
        matches.append(
            {
                "rule_code": rule.rule_code,
                "title": rule.title,
                "category": rule.category,
                "severity": rule.severity,
                "matched_phrases": snippets,
                "explanation": _localized_rule_explanation(rule, lang),
            }
        )

    risk_score = min(100, total_score)
    if risk_score >= 55 or any(m["severity"] == "high" for m in matches):
        overall_severity = "high" if risk_score >= 45 else "medium"
    elif risk_score >= 20:
        overall_severity = "medium"
    elif matches:
        overall_severity = "low"
    else:
        overall_severity = "none_detected"

    if matches:
        summary = (
            f"Detected {len(matches)} warning signal(s) commonly seen in suspicious {channel.replace('_', ' ')} messages. "
            "Pause and verify through official channels before responding."
        )
    elif is_benign_warning:
        summary = (
            "This text reads like a benign safety reminder advising against sharing credentials. "
            "Still verify the sender before taking any action."
        )
    else:
        summary = (
            "No configured scam patterns matched this message. However, no matches NEVER guarantees safety — "
            "always verify unsolicited financial requests independently."
        )

    ai_note: Optional[str] = None
    ai_provider = "rules_only"
    if use_ai_explanation and matches:
        fallback = (
            "Because multiple risk patterns appeared together, treat this solicitation as unverified. "
            "SmartMoney did not open any URLs and redacted sensitive details before analysis."
        )
        ai_note, ai_provider, _, _ = await generate_chat_reply_with_fallback(
            db,
            language=lang,
            system_instruction=(
                "You are a financial safety educator in India. Respond in plain text only (no HTML). "
                "Explain cautiously why the matched red flags merit verification. Never declare fraud "
                "with certainty and never advise opening links. Respond in language code: " + lang
            ),
            untrusted_context=(
                f"Channel: {channel}\n"
                f"Redacted text: {redacted_text[:1200]}\n"
                f"Matched categories: {', '.join(m['category'] for m in matches)}"
            ),
            user_id=user_id,
            fallback_text=fallback,
        )

    return {
        "channel": channel,
        "risk_score": risk_score,
        "severity": overall_severity,
        "is_benign_warning": is_benign_warning,
        "redacted_preview": redacted_text,
        "redactions_applied": redactions,
        "highlighted_phrases": highlighted_phrases,
        "matches": matches,
        "summary": summary,
        "ai_explanation": ai_note,
        "ai_provider": ai_provider,
        "next_steps": _safety_next_steps(lang),
        "official_reporting_links": OFFICIAL_REPORTING_LINKS,
        "important_notice": (
            "Privacy: Your raw message was NOT stored or logged, and NO URLs were opened. "
            "No rule match never implies a message is guaranteed safe."
        ),
    }
