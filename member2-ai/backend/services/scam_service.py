"""Financial Scam Detector & Static URL Safety Service.

STRICT SAFETY & PRIVACY GUARANTEES:
1. NEVER stores raw submitted text in the database or logs.
2. NEVER opens, pings, resolves DNS for, or fetches any submitted URL.
3. Redacts sensitive values (OTP, PIN, phone, email, PAN, Aadhaar, UPI, account digits)
   BEFORE returning redacted preview or running any optional AI explanation.
4. "No matches" NEVER implies a message is guaranteed safe.
5. Distinguishes benign safety warnings (e.g. "Never share your OTP" in en/hi/gu) from requests.
"""

from __future__ import annotations

import difflib
import re
import time
from typing import Any, Dict, List, Optional, Tuple
from urllib.parse import urlparse

from sqlalchemy.orm import Session

from backend.models.ai_models import ScamRule
from backend.services.ai_provider import generate_chat_reply_with_fallback
from backend.utils.constants import OFFICIAL_REPORTING_LINKS, normalize_language
from backend.utils.security import redact_sensitive_text

_RULE_CACHE_TTL = 300.0
_rules_cache: Tuple[float, List[Dict[str, Any]]] = (0.0, [])

# High-signal dictionary used for in-memory fuzzy typo correction (never stores raw user text)
_TYPO_DICTIONARY: List[str] = [
    "millionaire", "billionaire", "crorepati", "lakhpati", "wealthy", "course", "courses",
    "guaranteed", "guarantee", "assured", "promise", "promised", "profit", "profits", "return", "returns",
    "double", "triple", "income", "salary", "money", "investment", "invest", "investor", "trading",
    "trade", "trader", "crypto", "forex", "binary", "stock", "stocks", "share", "shares",
    "telegram", "whatsapp", "channel", "group", "mentorship", "mentor", "coaching", "workshop",
    "webinar", "masterclass", "program", "signals", "signal", "secret", "formula", "strategy",
    "password", "passcode", "account", "blocked", "block", "suspended", "suspend", "expired", "expire",
    "verify", "verification", "update", "urgent", "urgency", "immediately", "instant", "today", "tonight",
    "arrest", "digital", "police", "customs", "parcel", "courier", "laundering", "warrant", "officer",
    "deposit", "withdraw", "withdrawal", "transfer", "payment", "refund", "reward", "cashback", "bonus",
    "lottery", "winner", "prize", "commission", "registration", "processing", "clearance", "advance",
    "month", "months", "week", "weeks", "daily", "overnight", "quick", "quickly", "fast", "easy",
    "join", "joining", "enroll", "limited", "seats", "slots", "exclusive", "premium", "vip",
    "receive", "credit", "debit", "bank", "banking", "loan", "approval", "approved", "offer",
    "aadhaar", "pan", "kyc", "upi", "otp", "cvv", "pin", "link", "click", "download", "install",
    "anydesk", "teamviewer", "quicksupport", "electricity", "disconnected", "challan", "fastag",
    "youtube", "review", "task", "tasks", "prepaid", "parttime", "experience", "earn", "earning",
    "become", "rich", "richer", "freedom", "financial", "scheme", "opportunity", "jackpot",
    "scam", "fraud", "fake", "phishing", "alert", "reminder", "official", "government",
]
_TYPO_WORD_SET = set(_TYPO_DICTIONARY)
_TYPO_SKIP_WORDS = {
    "this", "that", "with", "from", "have", "will", "your", "they", "them", "then", "than",
    "what", "when", "where", "which", "would", "could", "should", "about", "after", "before",
    "want", "give", "send", "make", "take", "need", "know", "like", "just", "only", "also",
    "some", "more", "most", "very", "much", "many", "into", "over", "under", "been", "being",
    "here", "there", "their", "these", "those", "does", "done", "doing", "going", "good",
    "best", "next", "last", "first", "call", "text", "help", "please", "sorry", "thank",
    "thanks", "hello", "meeting", "friday", "budget", "review", "household", "savings",
    "scheduled", "quarterly", "never", "banks", "asks", "share", "note", "four", "five",
    "three", "zero", "seven", "eight", "nine", "hundred", "thousand", "lakh", "crore",
}
_TYPO_EXACT_MAP: Dict[str, str] = {
    "millanor": "millionaire",
    "milloner": "millionaire",
    "millonair": "millionaire",
    "millionair": "millionaire",
    "millioner": "millionaire",
    "bilionar": "billionaire",
    "billioner": "billionaire",
    "crorepaty": "crorepati",
    "crorpati": "crorepati",
    "lakhpaty": "lakhpati",
    "coursh": "course",
    "cours": "course",
    "corse": "course",
    "cource": "course",
    "guarenteed": "guaranteed",
    "garanted": "guaranteed",
    "garenteed": "guaranteed",
    "guarented": "guaranteed",
    "profyt": "profit",
    "proft": "profit",
    "mony": "money",
    "mny": "money",
    "telegrm": "telegram",
    "telgram": "telegram",
    "whastapp": "whatsapp",
    "wattsapp": "whatsapp",
    "whatsap": "whatsapp",
    "watsapp": "whatsapp",
    "doble": "double",
    "duble": "double",
    "pasword": "password",
    "passwrd": "password",
    "acount": "account",
    "accnt": "account",
    "verfy": "verify",
    "varify": "verify",
    "immediatly": "immediately",
    "imediatly": "immediately",
    "urgnt": "urgent",
    "bllock": "block",
    "blok": "block",
    "scme": "scheme",
    "schem": "scheme",
    "scem": "scam",
    "scamm": "scam",
    "frad": "fraud",
    "froud": "fraud",
    "recieve": "receive",
    "receve": "receive",
    "withdrw": "withdraw",
    "widraw": "withdraw",
    "depost": "deposit",
    "invst": "invest",
    "investmnt": "investment",
    "mentrship": "mentorship",
    "webnar": "webinar",
    "lotery": "lottery",
    "casback": "cashback",
    "refnd": "refund",
    "instnt": "instant",
    "aprov": "approve",
    "aproved": "approved",
    "kycc": "kyc",
    "otpp": "otp",
    "chalan": "challan",
    "coustms": "customs",
    "parcl": "parcel",
    "arresst": "arrest",
    "arest": "arrest",
    "secrt": "secret",
    "formla": "formula",
    "moth": "month",
    "mnth": "month",
    "wekk": "week",
    "daly": "daily",
    "jion": "join",
    "jon": "join",
    "erning": "earning",
    "ern": "earn",
    "paidd": "paid",
    "paymnt": "payment",
    "trnsfer": "transfer",
    "comission": "commission",
}


def _normalize_typos(text: str) -> Tuple[str, List[Dict[str, str]]]:
    """Correct common financial/scam misspellings in memory so fuzzy user text is caught."""
    if not text:
        return "", []
    corrections: List[Dict[str, str]] = []
    seen_orig = set()

    def _replace(match: re.Match) -> str:
        word = match.group(0)
        low = word.lower()
        if len(low) < 4 or low in _TYPO_WORD_SET or low in _TYPO_SKIP_WORDS or low.startswith("redacted"):
            return word

        target: Optional[str] = _TYPO_EXACT_MAP.get(low)
        if not target and low.isalpha() and len(low) >= 5:
            # Conservative fuzzy cutoff so normal English words like "meeting" aren't altered
            candidates = difflib.get_close_matches(low, _TYPO_DICTIONARY, n=1, cutoff=0.78)
            if candidates:
                cand = candidates[0]
                if cand != low and cand[0] == low[0] and abs(len(cand) - len(low)) <= 3:
                    target = cand

        if target and target != low:
            if low not in seen_orig:
                seen_orig.add(low)
                corrections.append({"original": word, "corrected": target})
            return target
        return word

    corrected_text = re.sub(r"\b[A-Za-z]{4,18}\b", _replace, text)
    return corrected_text, corrections

_BENIGN_SAFETY_PATTERN = re.compile(
    r"(?i)("
    r"\b(never|do\s+not|don'?t)\s+(?:ever\s+)?(?:ask\s+(?:you\s+)?to\s+)?(share|reveal|give|tell|forward|disclose|send|enter)\b.{0,35}\b(otp|pin|cvv|password|mpin|upi\s*pin)\b"
    r"|(?:कभी\s*(?:भी)?|किसी\s*को)\s*.{0,25}(?:otp|pin|cvv|पासवर्ड).{0,25}(?:साझा\s*न|न\s*बताएं|शेयर\s*न|नहीं\s*मांग|मत\s*बता)"
    r"|(?:otp|pin|cvv|पासवर्ड).{0,25}(?:किसी\s*को\s*न\s*बताएं|साझा\s*न\s*करें|शेयर\s*न\s*करें|मत\s*बताएं)"
    r"|(?:ક્યારેય|કોઈને)\s*.{0,25}(?:otp|pin|cvv|પાસવર્ડ).{0,25}(?:શેર\s*ન|આપશો\s*નહીં|જણાવશો\s*નહીં|માંગતા\s*નથી)"
    r"|(?:otp|pin|cvv|પાસવર્ડ).{0,25}(?:કોઈને\s*આપશો\s*નહીં|શેર\s*ન\s*કરો|જણાવશો\s*નહીં)"
    r")"
)

# Built-in modern Indian scam rules merged with DB rules (zero migration required!)
_BUILTIN_INDIAN_RULES: List[Dict[str, Any]] = [
    {
        "rule_code": "digital_arrest_extortion",
        "title": "Digital arrest / fake police or customs threat",
        "category": "impersonation",
        "pattern_regex": r"(?i)\b(digital\s+arrest|cbi\s+officer|cyber\s+police|narcotics\s+department|customs\s+parcel|fedex\s+parcel|money\s+laundering\s+case|arrest\s+warrant|stay\s+on\s+video\s+call|aadhaar\s+linked\s+to\s+illegal|डिजिटल\s*अरेस्ट|ડિજિટલ\s*અરેસ્ટ)\b",
        "severity": "high",
        "score_weight": 38,
        "explanation_en": "Indian law enforcement agencies (Police, CBI, ED, Customs) NEVER conduct 'digital arrests' over video calls or demand money to clear parcels/cases.",
        "explanation_hi": "पुलिस, सीबीआई या कस्टम कभी भी वीडियो कॉल पर 'डिजिटल अरेस्ट' नहीं करते और न ही पैसे की मांग करते हैं।",
        "explanation_gu": "પોલીસ, CBI કે કસ્ટમ્સ ક્યારેય વીડિયો કોલ પર 'ડિજિટલ અરેસ્ટ' કરતા નથી કે પૈસા માંગતા નથી.",
    },
    {
        "rule_code": "remote_access_app_scam",
        "title": "Remote access app install request",
        "category": "credential_request",
        "pattern_regex": r"(?i)\b(anydesk|teamviewer|quicksupport|rustdesk|alpemix|screen\s*share\s*app|download\s+support\s+app)\b",
        "severity": "high",
        "score_weight": 35,
        "explanation_en": "Installing remote-access apps like AnyDesk or TeamViewer lets scammers see your OTPs and drain your bank/UPI apps.",
        "explanation_hi": "AnyDesk या TeamViewer जैसे ऐप इंस्टॉल करवाने से ठग आपके फोन की स्क्रीन और OTP देख सकते हैं।",
        "explanation_gu": "AnyDesk કે TeamViewer જેવી એપથી છેતરપિંડી કરનારાઓ તમારી સ્ક્રીન અને OTP જોઈ શકે છે.",
    },
    {
        "rule_code": "fake_job_task_scam",
        "title": "Part-time task / rating / Telegram job scam",
        "category": "promised_returns",
        "pattern_regex": r"(?i)\b(earn\s+(?:₹|rs\.?)?\s*\d{3,6}\s*(?:daily|per\s+day)|part[- ]?time\s+online\s+job|like\s+youtube\s+videos?\s+and\s+earn|google\s+maps?\s+review\s+task|prepaid\s+task|work\s+from\s+home\s+no\s+experience\s+earn)\b",
        "severity": "high",
        "score_weight": 30,
        "explanation_en": "Task scams pay small amounts first to build trust, then demand large 'prepaid deposits' for fake merchant/review tasks that cannot be withdrawn.",
        "explanation_hi": "टास्क स्कैम पहले थोड़ा पैसा भेजकर भरोसा जीतते हैं और फिर 'प्रीपेड टास्क' के नाम पर बड़ी रकम ठग लेते हैं।",
        "explanation_gu": "ટાસ્ક સ્કેમમાં પહેલા થોડા પૈસા આપી વિશ્વાસ જીતીને પછી મોટી રકમ જમા કરાવી છેતરપિંડી થાય છે.",
    },
    {
        "rule_code": "upi_collect_refund_trap",
        "title": "UPI PIN / collect request refund trap",
        "category": "credential_request",
        "pattern_regex": r"(?i)\b(enter\s+(?:your\s+)?upi\s*pin\s+to\s+(?:receive|get|claim)|accept\s+(?:the\s+)?collect\s+request\s+to\s+receive|scan\s+qr\s+code\s+to\s+receive\s+money|cashback\s+voucher\s+scan\s+qr)\b",
        "severity": "high",
        "score_weight": 36,
        "explanation_en": "You NEVER need to enter your UPI PIN or scan a QR code to RECEIVE money. Entering a PIN always SENDS money out of your account.",
        "explanation_hi": "पैसे प्राप्त करने के लिए कभी भी UPI PIN डालने या QR कोड स्कैन करने की ज़रूरत नहीं होती।",
        "explanation_gu": "પૈસા મેળવવા માટે ક્યારેય UPI PIN નાખવાની કે QR કોડ સ્કેન કરવાની જરૂર નથી હોતી.",
    },
    {
        "rule_code": "utility_sim_challan_scam",
        "title": "Fake electricity bill / SIM / FASTag / challan disconnection",
        "category": "urgency",
        "pattern_regex": r"(?i)\b(electricity\s+(?:power\s+)?will\s+be\s+disconnected|sim\s+(?:card\s+)?will\s+be\s+blocked|fastag\s+blacklisted|e-?challan\s+pending|pan\s+card\s+suspended|tonight\s+at\s+\d{1,2}[:.]?\d{0,2}\s*pm\s+call)\b",
        "severity": "high",
        "score_weight": 28,
        "explanation_en": "Official utilities, telecom operators, and traffic portals do not threaten same-night disconnection via personal phone numbers or shortened links.",
        "explanation_hi": "बिजली विभाग, टेलीकॉम या ट्रैफिक पुलिस व्यक्तिगत नंबर से तुरंत कनेक्शन काटने की धमकी नहीं देते।",
        "explanation_gu": "વીજળી વિભાગ, ટેલિકોમ કે ટ્રાફિક પોલીસ અંગત નંબરથી તાત્કાલિક જોડાણ કાપવાની ધમકી આપતા નથી.",
    },
    {
        "rule_code": "unregulated_crypto_forex",
        "title": "Guaranteed crypto / forex / binary trading pitch",
        "category": "promised_returns",
        "pattern_regex": r"(?i)\b(guaranteed\s+(?:crypto|forex|binary)\s+(?:profit|return)|ai\s+trading\s+bot\s+\d+%\s+daily|recovery\s+agent\s+for\s+scammed\s+money|account\s+handling\s+profit\s+sharing)\b",
        "severity": "high",
        "score_weight": 28,
        "explanation_en": "Unregistered 'AI trading bots', guaranteed forex/crypto profits, and fake 'scam recovery agents' are high-risk fraud patterns.",
        "explanation_hi": "गारंटीड क्रिप्टो/फॉरेक्स मुनाफा, AI ट्रेडिंग बॉट या फर्जी रिकवरी एजेंट उच्च जोखिम वाली ठगी के संकेत हैं।",
        "explanation_gu": "ગેરંટીડ ક્રિપ્ટો/ફોરેક્સ નફો, AI ટ્રેડિંગ બોટ કે નકલી રિકવરી એજન્ટ જોખમી છેતરપિંડીના સંકેત છે.",
    },
    {
        "rule_code": "hindi_gujarati_scam_signals",
        "title": "Suspicious Hindi/Gujarati return or urgency claim",
        "category": "multilingual_alert",
        "pattern_regex": r"(गारंटीड\s*(?:रिटर्न|मुनाफा|लाभ)|पैसा\s*डबल|खाता\s*ब्लॉक|तुरंत\s*क्लिक\s*करें|केवाईसी\s*अपडेट|બેંક\s*ખાતું\s*બ્લોક|પૈસા\s*બમણા|ગેરંટીડ\s*વળતર|તરત\s*ક્લિક\s*કરો|કેવાયસી\s*અપડેટ)",
        "severity": "high",
        "score_weight": 28,
        "explanation_en": "Detected high-pressure or guaranteed-return phrasing in Hindi/Gujarati commonly used in KYC phishing and investment scams.",
        "explanation_hi": "संदेश में गारंटीड लाभ, पैसा डबल या खाता ब्लॉक जैसी जोखिमपूर्ण शब्दावली पाई गई है।",
        "explanation_gu": "સંદેશમાં ગેરંટીડ વળતર, પૈસા બમણા કે ખાતું બ્લોક થવા જેવા શંકાસ્પદ શબ્દો મળ્યા છે.",
    },
    {
        "rule_code": "get_rich_quick_promise",
        "title": "Unrealistic get-rich-quick / millionaire promise",
        "category": "unrealistic_claims",
        "pattern_regex": r"(?i)\b((?:become|be|make\s+you|turn\s+you\s+into)\s+(?:a\s+|an\s+)?(?:millionaire|billionaire|crorepati|lakhpati|rich|wealthy)|get\s+rich\s+(?:quick|fast|overnight)|make\s+money\s+(?:fast|quickly|overnight|easily|from\s+home)|easy\s+money|overnight\s+(?:wealth|success|profit)|financial\s+freedom\s+in\s+(?:\d+|one|two|three)\s*(?:day|days|week|weeks|month|months))\b",
        "severity": "high",
        "score_weight": 34,
        "explanation_en": "Promises of becoming a millionaire/crorepati or getting rich in days or weeks are classic high-risk hooks used in fake courses and money-doubling scams.",
        "explanation_hi": "कम समय में करोड़पति या अमीर बनने के दावे फर्जी कोर्स या निवेश ठगी का सबसे आम संकेत हैं।",
        "explanation_gu": "ઓછા સમયમાં કરોડપતિ કે અમીર બનવાના દાવા નકલી કોર્સ કે રોકાણ છેતરપિંડીનું મુખ્ય ચિહ્ન છે.",
    },
    {
        "rule_code": "informal_payment_solicitation",
        "title": "Direct informal payment request",
        "category": "advance_payment",
        "pattern_regex": r"(?i)\b((?:give|send|pay|transfer|gpay|phonepe|paytm)\s+(?:me|us)\s+(?:₹|rs\.?|inr)?\s*\d[\d,]*(?:\.\d+)?|just\s+pay\s+(?:₹|rs\.?|inr)?\s*\d[\d,]*|only\s+(?:₹|rs\.?|inr)?\s*\d[\d,]*(?:\s+rupees)?\s+(?:for\s+it|to\s+join|to\s+start|fee|now|entry)|invest\s+(?:just\s+|only\s+)?(?:₹|rs\.?|inr)?\s*\d[\d,]*(?:\s+and\s+get))\b",
        "severity": "high",
        "score_weight": 30,
        "explanation_en": "Asking directly for upfront cash/UPI ('give me ₹1000', 'send me 500') before showing verifiable credentials is a strong scam warning sign.",
        "explanation_hi": "किसी अज्ञात व्यक्ति द्वारा सीधे पैसे भेजने ('मुझे 1000 दो') की मांग करना ठगी का गंभीर संकेत है।",
        "explanation_gu": "અજાણી વ્યક્તિ દ્વારા સીધા પૈસા માંગવા ('મને 1000 આપો') એ છેતરપિંડીનો ગંભીર સંકેત છે.",
    },
    {
        "rule_code": "paid_course_scheme_pitch",
        "title": "Unsolicited paid course / secret formula pitch",
        "category": "group_pressure",
        "pattern_regex": r"(?i)\b((?:join|buy|enroll\s+in|pay\s+for)\s+(?:my|our|this)\s+(?:(?:paid|secret|vip|exclusive|private|free|telegram|whatsapp|online|crypto|forex|stock|trading|investment)\s+){0,3}(?:course|class|batch|program|mentorship|webinar|masterclass|workshop|signals?|group|channel|community)|secret\s+(?:formula|strategy|trick|method)\s+to\s+(?:make|earn|win)|dm\s+(?:me|us)\s+to\s+(?:earn|start|join|learn))\b",
        "severity": "medium",
        "score_weight": 22,
        "explanation_en": "Unsolicited pitches selling a 'secret course', batch, or mentorship alongside quick-wealth claims are commonly unregulated marketing traps or scams.",
        "explanation_hi": "अमीर बनने के दावे के साथ अनजान 'कोर्स', बैच या मेंटरशिप बेचना अक्सर बिना नियम वाली योजना या ठगी होती है।",
        "explanation_gu": "અમીર બનવાના દાવા સાથે અજાણ્યો 'કોર્સ', બેચ કે મેન્ટરશિપ વેચવો એ ઘણીવાર છેતરપિંડી હોય છે.",
    },
    {
        "rule_code": "short_timeframe_wealth_hook",
        "title": "Extreme short-timeframe return claim",
        "category": "urgency",
        "pattern_regex": r"(?i)\bin\s+(?:just\s+)?(?:one|two|three|seven|1|2|3|5|7|10|15|30)\s*(?:day|days|week|weeks|month|months)\b",
        "severity": "low",
        "score_weight": 10,
        "explanation_en": "Short deadlines like 'in one month' or 'in 7 days' become a major red flag when paired with wealth promises or payment requests.",
        "explanation_hi": "'एक महीने में' या '7 दिन में' जैसे कम समय के दावे, पैसों के वादे के साथ मिलकर बड़ा जोखिम संकेत बनते हैं।",
        "explanation_gu": "'એક મહિનામાં' કે '7 દિવસમાં' જેવા ટૂંકા સમયના દાવા પૈસાના વચન સાથે જોખમી બને છે.",
    },
]

_URL_EXTRACT_RE = re.compile(
    r"(?i)\b((?:https?://)?(?:[a-z0-9-]+\.)+(?:[a-z]{2,}|xyz|top|click|loan|vip|icu|buzz|info|online|site|shop|cc|tk|ml|ga)(?:/[^\s<>\"']*)?|"
    r"https?://\d{1,3}(?:\.\d{1,3}){3}(?::\d+)?(?:/[^\s<>\"']*)?)"
)
_SHORTENER_DOMAINS = {"bit.ly", "tinyurl.com", "t.me", "wa.me", "rb.gy", "shorturl.at", "cutt.ly", "is.gd", "goo.gl", "ow.ly"}
_SUSPICIOUS_TLDS = {".xyz", ".top", ".click", ".loan", ".vip", ".icu", ".buzz", ".tk", ".ml", ".ga", ".cf", ".work", ".zip"}
_BRAND_KEYWORDS = ("sbi", "hdfc", "icici", "axis", "kotak", "rbi", "sebi", "uidai", "aadhaar", "pan", "incometax", "epfo", "paytm", "phonepe", "gpay", "npci", "lic", "kyc", "fastag", "challan")
_OFFICIAL_DOMAINS = {
    "rbi.org.in", "sebi.gov.in", "cybercrime.gov.in", "sachet.rbi.org.in",
    "scores.sebi.gov.in", "incometax.gov.in", "uidai.gov.in", "epfindia.gov.in",
    "onlinesbi.sbi", "hdfcbank.com", "icicibank.com", "axisbank.com", "kotak.com",
    "cert-in.org.in", "npci.org.in",
}


def _analyze_urls_static(text: str) -> List[Dict[str, Any]]:
    """Inspect URL strings purely statically — NEVER fetches, pings, or resolves DNS!"""
    results: List[Dict[str, Any]] = []
    seen = set()
    for match in _URL_EXTRACT_RE.finditer(text or ""):
        raw = match.group(1).rstrip(".,);!\"'")
        key = raw.lower()
        if key in seen or key.startswith("[redacted"):
            continue
        seen.add(key)
        probe = raw if raw.lower().startswith(("http://", "https://")) else f"https://{raw}"
        try:
            parsed = urlparse(probe)
            host = (parsed.hostname or "").lower().lstrip("www.")
        except Exception:
            continue
        if not host:
            continue

        flags: List[str] = []
        risk = "low"
        if raw.lower().startswith("http://"):
            flags.append("Uses unencrypted HTTP instead of HTTPS")
            risk = "medium"
        if re.fullmatch(r"\d{1,3}(?:\.\d{1,3}){3}", host):
            flags.append("Raw IP address link (often used to hide phishing hosts)")
            risk = "high"
        if host in _SHORTENER_DOMAINS:
            flags.append("Shortened/redirect link hides the real destination")
            risk = "high" if risk == "high" else "medium"
        if host.startswith("xn--") or ".xn--" in host:
            flags.append("Punycode domain (possible lookalike characters)")
            risk = "high"
        if any(host.endswith(tld) for tld in _SUSPICIOUS_TLDS):
            flags.append("High-risk disposable domain extension")
            risk = "high"
        is_official = any(host == d or host.endswith(f".{d}") for d in _OFFICIAL_DOMAINS)
        if not is_official and any(b in host for b in _BRAND_KEYWORDS):
            flags.append("Contains bank/regulator/KYC keyword on a non-official domain")
            risk = "high"
        if is_official:
            flags.append("Matches a known official domain string (still verify spelling carefully)")
            risk = "low"

        results.append(
            {
                "url_text": raw[:140],
                "domain": host[:100],
                "risk": risk,
                "flags": flags or ["No static string warning found — still verify before clicking"],
                "fetched": False,
            }
        )
        if len(results) >= 5:
            break
    return results


def _load_cached_rules(db: Session) -> List[Dict[str, Any]]:
    global _rules_cache
    now = time.monotonic()
    if _rules_cache[1] and (now - _rules_cache[0]) < _RULE_CACHE_TTL:
        return _rules_cache[1]

    combined: List[Dict[str, Any]] = []
    seen_codes = set()
    try:
        db_rules = db.query(ScamRule).filter(ScamRule.is_active.is_(True)).all()
        for r in db_rules:
            combined.append(
                {
                    "rule_code": r.rule_code,
                    "title": r.title,
                    "category": r.category,
                    "pattern_regex": r.pattern_regex,
                    "severity": r.severity,
                    "score_weight": int(r.score_weight),
                    "explanation_en": r.explanation_en,
                    "explanation_hi": r.explanation_hi,
                    "explanation_gu": r.explanation_gu,
                }
            )
            seen_codes.add(r.rule_code)
    except Exception:
        pass

    for br in _BUILTIN_INDIAN_RULES:
        if br["rule_code"] not in seen_codes:
            combined.append(br)

    _rules_cache = (now, combined)
    return combined


def _localized_rule_explanation(rule: Dict[str, Any], lang: str) -> str:
    if lang == "hi" and rule.get("explanation_hi"):
        return rule["explanation_hi"]
    if lang == "gu" and rule.get("explanation_gu"):
        return rule["explanation_gu"]
    return rule.get("explanation_en", "")


def _safety_next_steps(lang: str) -> List[str]:
    if lang == "hi":
        return [
            "किसी अनजान लिंक पर क्लिक न करें और न ही OTP/PIN/CVV साझा करें।",
            "बैंक या ब्रोकर से सीधे उनकी आधिकारिक वेबसाइट या ऐप के माध्यम से संपर्क करें।",
            "AnyDesk/TeamViewer जैसा रिमोट ऐप कभी इंस्टॉल न करें और न ही पैसे पाने के लिए UPI PIN डालें।",
            "संदिग्ध संदेश या वित्तीय ठगी की शिकायत तुरंत 1930 या cybercrime.gov.in पर करें।",
        ]
    if lang == "gu":
        return [
            "કોઈ અજાણી લિંક પર ક્લિક ન કરો અને OTP/PIN/CVV ક્યારેય શેર ન કરો.",
            "બેંક કે બ્રોકરનો સીધો તેમની સત્તાવાર વેબસાઇટ અથવા એપ દ્વારા સંપર્ક કરો.",
            "AnyDesk/TeamViewer જેવી રિમોટ એપ ઇન્સ્ટોલ ન કરો અને પૈસા મેળવવા UPI PIN ન નાખો.",
            "શંકાસ્પદ સંદેશ અથવા નાણાકીય છેતરપિંડીની ફરિયાદ તરત 1930 અથવા cybercrime.gov.in પર કરો.",
        ]
    return [
        "Do not click unfamiliar links, transfer upfront fees, or share OTP/PIN/CVV/passwords.",
        "Never install remote-access apps (AnyDesk/TeamViewer) or enter a UPI PIN to 'receive' money.",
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

    # Fuzzy typo normalization in memory so informal user-written text like "millanor"/"coursh" is caught!
    normalized_text, typo_corrections = _normalize_typos(redacted_text)

    # Static-only URL inspection (zero outbound requests!)
    url_analysis = _analyze_urls_static(redacted_text)

    # Detect benign safety warnings ("never share OTP") in English/Hindi/Gujarati
    is_benign_warning = bool(
        _BENIGN_SAFETY_PATTERN.search(redacted_text)
        or _BENIGN_SAFETY_PATTERN.search(normalized_text)
    )

    rules = _load_cached_rules(db)
    matches: List[Dict[str, Any]] = []
    highlighted_phrases: List[str] = []
    total_score = 0

    for rule in rules:
        # Skip credential_request rule if the text is clearly a benign "never share OTP" advisory
        if rule["category"] == "credential_request" and is_benign_warning:
            continue
        try:
            pattern = re.compile(rule["pattern_regex"])
        except re.error:
            continue
        # Search redacted original first; fall back to typo-normalized version
        found = list(pattern.finditer(redacted_text))
        matched_source = redacted_text
        if not found and normalized_text != redacted_text:
            found = list(pattern.finditer(normalized_text))
            matched_source = normalized_text
        if not found:
            continue
        snippets = []
        for m in found[:3]:
            frag = m.group(0).strip()
            if frag and frag not in snippets:
                snippets.append(frag)
            if frag and frag not in highlighted_phrases:
                highlighted_phrases.append(frag)
        total_score += int(rule["score_weight"])
        note = _localized_rule_explanation(rule, lang)
        if matched_source == normalized_text and typo_corrections:
            note += " (Matched after auto-correcting spelling.)"
        matches.append(
            {
                "rule_code": rule["rule_code"],
                "title": rule["title"],
                "category": rule["category"],
                "severity": rule["severity"],
                "matched_phrases": snippets,
                "explanation": note,
            }
        )

    # Suppress standalone "short_timeframe_wealth_hook" noise on benign messages like "meeting in 3 days"
    matched_codes = {m["rule_code"] for m in matches}
    if matched_codes == {"short_timeframe_wealth_hook"}:
        matches = []
        total_score = 0
        matched_codes = set()

    # Behavioral combo bonus: wealth promise + payment ask or paid course pitch
    if (
        "get_rich_quick_promise" in matched_codes
        and ("informal_payment_solicitation" in matched_codes or "paid_course_scheme_pitch" in matched_codes)
    ):
        total_score += 18
        matches.append(
            {
                "rule_code": "classic_wealth_payment_combo",
                "title": "Combined wealth promise + upfront payment pitch",
                "category": "high_risk_combo",
                "severity": "high",
                "matched_phrases": [],
                "explanation": (
                    "This message combines a fast-wealth promise with an upfront money or paid-course ask. "
                    "Legitimate educators and SEBI-registered advisors never promise quick riches for a joining fee."
                ),
            }
        )

    # Add URL risk boost (static string analysis only)
    for ua in url_analysis:
        if ua["risk"] == "high":
            total_score += 20
        elif ua["risk"] == "medium":
            total_score += 10

    risk_score = min(100, total_score)
    if risk_score >= 55 or any(m["severity"] == "high" for m in matches) or any(u["risk"] == "high" for u in url_analysis):
        overall_severity = "high" if risk_score >= 45 else "medium"
    elif risk_score >= 20:
        overall_severity = "medium"
    elif matches or any(u["risk"] == "medium" for u in url_analysis):
        overall_severity = "low"
    else:
        overall_severity = "none_detected"

    if matches or any(u["risk"] == "high" for u in url_analysis):
        summary = (
            f"Detected {len(matches)} risk pattern(s)"
            + (f" and {sum(1 for u in url_analysis if u['risk'] != 'low')} suspicious link indicator(s)" if url_analysis else "")
            + f" commonly seen in suspicious {channel.replace('_', ' ')} messages. Pause and verify through official channels."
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
    if use_ai_explanation and (matches or url_analysis):
        fallback = (
            "Because multiple risk signals appeared together, treat this message as unverified. "
            "Do not click any link, transfer fees, share OTP/PIN, or install remote-access apps. "
            "SmartMoney inspected links strictly as static text and never opened them."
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
                f"Matched categories: {', '.join(m['category'] for m in matches)}\n"
                f"Static URL flags: {[u['flags'] for u in url_analysis]}"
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
        "normalized_preview": normalized_text if typo_corrections else None,
        "typo_corrections": typo_corrections,
        "redactions_applied": redactions,
        "highlighted_phrases": highlighted_phrases,
        "matches": matches,
        "url_analysis": url_analysis,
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
