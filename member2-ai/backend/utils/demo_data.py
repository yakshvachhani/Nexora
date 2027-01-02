"""Reference categories, active public news sources, and scam rules.

Hardcoded fictional articles and example.invalid URLs have been removed so
news comes dynamically from the database or live public RSS feeds.
"""

from __future__ import annotations

from typing import Any, Dict, List

DEMO_CATEGORIES: List[Dict[str, str]] = [
    {"slug": "economy", "name_en": "Indian Economy", "name_hi": "भारतीय अर्थव्यवस्था", "name_gu": "ભારતીય અર્થતંત્ર"},
    {"slug": "rbi_policy", "name_en": "RBI & Rates", "name_hi": "आरबीआई और ब्याज दरें", "name_gu": "RBI અને વ્યાજ દરો"},
    {"slug": "markets", "name_en": "Stock Market", "name_hi": "शेयर बाजार", "name_gu": "શેરબજાર"},
    {"slug": "banking", "name_en": "Banking & Loans", "name_hi": "बैंकिंग और लोन", "name_gu": "બેંકિંગ અને લોન"},
    {"slug": "commodities", "name_en": "Commodities & Fuel", "name_hi": "कमोडिटी और ईंधन", "name_gu": "કોમોડિટી અને ઇંધણ"},
    {"slug": "currency", "name_en": "Currency & Trade", "name_hi": "मुद्रा और व्यापार", "name_gu": "ચલણ અને વેપાર"},
    {"slug": "personal_finance", "name_en": "Personal Finance", "name_hi": "व्यक्तिगत वित्त", "name_gu": "વ્યક્તિગત નાણાં"},
    {"slug": "taxation", "name_en": "Taxation & Policy", "name_hi": "कर और नीति", "name_gu": "કર અને નીતિ"},
    {"slug": "safety", "name_en": "Financial Safety", "name_hi": "वित्तीय सुरक्षा", "name_gu": "નાણાકીય સુરક્ષા"},
]

DEMO_SOURCES: List[Dict[str, str]] = [
    {
        "slug": "rbi_press_rss",
        "name": "RBI Press Releases (RSS)",
        "source_type": "official",
        "base_url": "https://www.rbi.org.in/",
        "feed_url": "https://www.rbi.org.in/pressreleases_rss.xml",
        "license_note": "Official public regulator release links and permitted metadata.",
        "trust_tier": "official",
    },
    {
        "slug": "sebi_rss",
        "name": "SEBI Media & Circulars",
        "source_type": "official",
        "base_url": "https://www.sebi.gov.in/",
        "feed_url": "https://www.sebi.gov.in/sebirss.xml",
        "license_note": "Official regulator links and headlines only.",
        "trust_tier": "official",
    },
    {
        "slug": "gdelt_india_finance",
        "name": "GDELT Project — India Finance",
        "source_type": "gdelt",
        "base_url": "https://www.gdeltproject.org/",
        "feed_url": "https://api.gdeltproject.org/api/v2/doc/doc",
        "license_note": "GDELT open metadata index; links back to original publishers.",
        "trust_tier": "aggregator",
    },
]

DEMO_SCAM_RULES: List[Dict[str, Any]] = [
    {
        "rule_code": "promised_guaranteed_returns",
        "title": "Guaranteed or fixed high returns",
        "category": "promised_returns",
        "pattern_regex": r"(?i)\b(guaranteed|100%\s*sure|fixed\s*daily|assured\s*profit|risk[- ]?free)\s*(?:return|returns|profit|income|gain|roi)?\b",
        "severity": "high",
        "score_weight": 28,
        "explanation_en": "Regulated market investments never guarantee fixed high returns. Promises of risk-free or assured profits are a classic warning sign.",
        "explanation_hi": "नियमित बाजार निवेश कभी भी निश्चित या जोखिम-मुक्त उच्च रिटर्न की गारंटी नहीं देते। यह ठगी का एक प्रमुख संकेत हो सकता है।",
        "explanation_gu": "નિયંત્રિત બજાર રોકાણ ક્યારેય નિશ્ચિત કે જોખમ-મુક્ત ઊંચા વળતરની ખાતરી આપતા નથી. આ છેતરપિંડીનું મુખ્ય ચિહ્ન હોઈ શકે છે.",
    },
    {
        "rule_code": "unrealistic_multiplier_claim",
        "title": "Unrealistic return multiplier",
        "category": "unrealistic_claims",
        "pattern_regex": r"(?i)\b(double\s+(?:your\s+)?money|triple\s+(?:your\s+)?money|5x|10x|20x|50x|100x|500%|1000%|multibagger\s+in\s+\d+\s*(?:day|days|week|weeks|month))\b",
        "severity": "high",
        "score_weight": 24,
        "explanation_en": "Claims of doubling money quickly or extreme short-term multipliers rarely match real market risk and should be treated cautiously.",
        "explanation_hi": "कम समय में पैसा दोगुना करने या अत्यधिक रिटर्न के दावे वास्तविक बाजार जोखिम से मेल नहीं खाते।",
        "explanation_gu": "ઓછા સમયમાં પૈસા બમણા કરવાના કે અતિશય વળતરના દાવા વાસ્તવિક બજાર જોખમ સાથે મેળ ખાતા નથી.",
    },
    {
        "rule_code": "otp_credential_request",
        "title": "OTP / PIN / Password request",
        "category": "credential_request",
        "pattern_regex": r"(?i)(?<!never\s)(?<!do not\s)(?<!don't\s)(?<!not\s)\b(share|send|enter|verify|tell\s+us|forward|provide)\b.{0,30}\b(otp|pin|cvv|password|mpin|upi\s*pin|passcode)\b",
        "severity": "high",
        "score_weight": 35,
        "explanation_en": "Banks, RBI, SEBI, and brokers never ask you to share an OTP, PIN, CVV, or password. Sharing them can drain your account immediately.",
        "explanation_hi": "बैंक, आरबीआई या सेबी कभी भी OTP, PIN, CVV या पासवर्ड नहीं मांगते। इन्हें साझा करने से तुरंत नुकसान हो सकता है।",
        "explanation_gu": "બેંક, RBI કે SEBI ક્યારેય OTP, PIN, CVV કે પાસવર્ડ માંગતા નથી. તે શેર કરવાથી તાત્કાલિક નુકસાન થઈ શકે છે.",
    },
    {
        "rule_code": "urgency_pressure",
        "title": "Artificial urgency or countdown",
        "category": "urgency",
        "pattern_regex": r"(?i)\b(act\s+now|urgent|immediately|last\s+chance|limited\s+slots|only\s+\d+\s*(?:minutes|hours|seats)|account\s+will\s+be\s+blocked|kyc\s+expir|today\s+only|hurry)\b",
        "severity": "medium",
        "score_weight": 16,
        "explanation_en": "Scammers create fear or time pressure so you act before verifying details with official sources.",
        "explanation_hi": "ठग डर या जल्दबाज़ी का माहौल बनाते हैं ताकि आप आधिकारिक जांच से पहले कदम उठा लें।",
        "explanation_gu": "છેતરપિંડી કરનારાઓ ઉતાવળ કે ડર ઊભો કરે છે જેથી તમે ચકાસણી કર્યા પહેલા પગલું ભરી લો.",
    },
    {
        "rule_code": "advance_fee_payment",
        "title": "Advance fee / deposit demand",
        "category": "advance_payment",
        "pattern_regex": r"(?i)\b(pay\s+(?:a\s+)?(?:registration|processing|unlock|release|tax|clearance)\s+fee|advance\s+(?:fee|payment|deposit)|transfer\s+to\s+personal\s+(?:upi|account)|pay\s+first\s+to\s+withdraw)\b",
        "severity": "high",
        "score_weight": 26,
        "explanation_en": "Demanding upfront fees to release profits, loan approvals, or IPO allotments is a common advance-fee scam pattern.",
        "explanation_hi": "लाभ, लोन या आईपीओ निकालने से पहले अग्रिम शुल्क मांगना एक सामान्य ठगी पैटर्न है।",
        "explanation_gu": "નફો, લોન કે IPO મેળવવા માટે અગાઉથી ફી માંગવી એ સામાન્ય છેતરપિંડીની રીત છે.",
    },
    {
        "rule_code": "suspicious_short_link",
        "title": "Suspicious or shortened link text",
        "category": "suspicious_link",
        "pattern_regex": r"(?i)(bit\.ly/|tinyurl\.com/|t\.me/|wa\.me/|rb\.gy/|shorturl\.at/|http://\S+|click\s+(?:this|the)\s+link\s+to\s+(?:claim|update|verify|unblock))",
        "severity": "medium",
        "score_weight": 18,
        "explanation_en": "Shortened, non-HTTPS, or urgent verification links can hide phishing websites. SmartMoney never opens submitted URLs.",
        "explanation_hi": "छोटे या संदिग्ध लिंक फ़िशिंग वेबसाइटों की ओर ले जा सकते हैं। किसी भी अनजान लिंक को न खोलें।",
        "explanation_gu": "ટૂંકા કે શંકાસ્પદ લિંક ફિશિંગ વેબસાઇટ પર લઈ જઈ શકે છે. અજાણી લિંક ક્યારેય ખોલશો નહીં.",
    },
    {
        "rule_code": "impersonation_authority",
        "title": "Potential impersonation / false authority",
        "category": "impersonation",
        "pattern_regex": r"(?i)\b(sebi\s+approved\s+(?:tip|group|signal)|rbi\s+officer\s+calling|official\s+bonus\s+lottery|government\s+guaranteed\s+scheme\s+whatsapp|inside\s+(?:tip|info)|operator\s+news)\b",
        "severity": "high",
        "score_weight": 24,
        "explanation_en": "Fraud messages often misuse regulator names like SEBI or RBI to look credible. Verify directly on official .gov.in or .org.in portals.",
        "explanation_hi": "संदिग्ध संदेश भरोसा जीतने के लिए SEBI या RBI का नाम गलत तरीके से उपयोग करते हैं।",
        "explanation_gu": "શંકાસ્પદ સંદેશા વિશ્વાસ જીતવા માટે SEBI અથવા RBI ના નામનો ખોટો ઉપયોગ કરી શકે છે.",
    },
    {
        "rule_code": "group_join_pressure",
        "title": "Pressure to join private trading group",
        "category": "group_pressure",
        "pattern_regex": r"(?i)\b(join\s+(?:our|my|vip|free)?\s*(?:telegram|whatsapp)\s*(?:group|channel)|vip\s+(?:trading|stock|ipo)\s+(?:group|signals)|limited\s+vip\s+access)\b",
        "severity": "medium",
        "score_weight": 18,
        "explanation_en": "Unsolicited invitations to VIP Telegram or WhatsApp stock-tip groups frequently promote unregulated schemes or pump-and-dump narratives.",
        "explanation_hi": "अनजान VIP टेलीग्राम या व्हाट्सएप स्टॉक टिप समूहों में जुड़ने का दबाव जोखिमपूर्ण हो सकता है।",
        "explanation_gu": "અજાણ્યા VIP ટેલિગ્રામ કે વોટ્સએપ સ્ટોક ટિપ ગ્રુપમાં જોડાવાનું દબાણ જોખમી હોઈ શકે છે.",
    },
    {
        "rule_code": "unrealistic_loan_offer",
        "title": "No-verification instant loan offer",
        "category": "false_authority",
        "pattern_regex": r"(?i)\b(instant\s+loan\s+without\s+(?:kyc|cibil|documents|verification)|zero\s+interest\s+personal\s+loan\s+approved|pre[- ]?approved\s+loan\s+click)\b",
        "severity": "medium",
        "score_weight": 20,
        "explanation_en": "Regulated lenders verify KYC and creditworthiness. Unsolicited zero-document loan offers can lead to fee scams or data theft.",
        "explanation_hi": "वैध बैंक और NBFC हमेशा KYC और क्रेडिट जांच करते हैं। बिना दस्तावेज़ तुरंत लोन के संदेश संदिग्ध होते हैं।",
        "explanation_gu": "માન્ય બેંકો અને NBFC હંમેશા KYC અને ક્રેડિટ તપાસ કરે છે. દસ્તાવેજ વગરની ત્વરિત લોનની ઓફર શંકાસ્પદ હોય છે.",
    },
]


def get_demo_articles() -> List[Dict[str, Any]]:
    """No hardcoded fictional articles are seeded automatically."""
    return []
