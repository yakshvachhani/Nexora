"""Core intelligence services: Explanations, Personal Impact, Surat Local Impact,
One News Multiple Perspectives, Evidence Explainers, Daily Briefing, Quiz Wording.
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from sqlalchemy.orm import Session

from backend.models.ai_models import Article, Explanation, PersonalizedImpact
from backend.schemas.ai_schemas import (
    EvidenceExplainResponse,
    QuizWordingResponse,
    StructuredExplanationPayload,
    UserProfile,
)
from backend.services.ai_provider import generate_structured_with_fallback
from backend.utils.constants import normalize_language


def localize_article(article: Article, lang: str = "en", is_bookmarked: bool = False) -> Dict[str, Any]:
    code = normalize_language(lang)
    title = article.title
    excerpt = article.excerpt
    if code == "hi":
        title = article.title_hi or article.title
        excerpt = article.excerpt_hi or article.excerpt
    elif code == "gu":
        title = article.title_gu or article.title
        excerpt = article.excerpt_gu or article.excerpt

    source_info = None
    if article.source:
        source_info = {
            "id": article.source.id,
            "slug": article.source.slug,
            "name": article.source.name,
            "source_type": article.source.source_type,
            "trust_tier": article.source.trust_tier,
            "base_url": article.source.base_url,
        }

    return {
        "id": article.id,
        "cluster_id": article.cluster_id,
        "category_slug": article.category_slug,
        "primary_topic": article.primary_topic,
        "topics": [t.topic_slug for t in article.topics],
        "entities": [
            {"type": e.entity_type, "value": e.entity_value}
            for e in article.entities
        ],
        "title": title,
        "excerpt": excerpt,
        "canonical_url": article.canonical_url,
        "author": article.author,
        "language": code,
        "reading_time_minutes": article.reading_time_minutes,
        "trending_score": float(article.trending_score or 0),
        "is_featured": bool(article.is_featured),
        "is_demo": bool(article.is_demo),
        "is_bookmarked": is_bookmarked,
        "version": article.version,
        "moderation_status": article.moderation_status,
        "source": source_info,
        "published_at": article.published_at.isoformat() + "Z" if article.published_at else None,
        "ingested_at": article.ingested_at.isoformat() + "Z" if article.ingested_at else None,
        "recommended_links": _recommended_links_for_topic(article.id, article.primary_topic),
    }


def _recommended_links_for_topic(article_id: int, topic: str) -> Dict[str, str]:
    links = {
        "learn": f"/learn/{topic}",
        "quiz": f"/quiz/{topic}?article_id={article_id}",
    }
    if topic == "interest_rates" or article_id == 123:
        links["calculator"] = "/calculators/emi?rate=8.5&change=0.25"
    elif topic in {"inflation", "commodities"}:
        links["calculator"] = "/calculators/expense-impact"
    elif topic in {"retirement", "personal_finance"}:
        links["calculator"] = "/calculators/inflation"
    else:
        links["calculator"] = "/calculators/budget"
    return links


def build_article_facts(article: Article, lang: str = "en") -> Dict[str, Any]:
    loc = localize_article(article, lang)
    return {
        "article_id": article.id,
        "title": loc["title"],
        "topic": article.primary_topic,
        "verified_facts": article.verified_facts_json or [],
        "key_numbers": article.key_numbers_json or [],
        "definitions": article.definitions_json or [],
        "source_urls": [article.canonical_url],
        "published_at": loc["published_at"],
        "is_demo": bool(article.is_demo),
    }


def _template_explanation(article: Article, lang: str, difficulty: str) -> Dict[str, Any]:
    """Structured prewritten offline fallback clearly labeled as template (not model output)."""
    loc = localize_article(article, lang)
    is_123 = article.id == 123
    facts = list(article.verified_facts_json or [loc["excerpt"]])
    nums = list(article.key_numbers_json or [])
    defs = list(article.definitions_json or [])

    if is_123:
        if difficulty == "eli15":
            what = (
                "Think of the RBI like the main supplier of money to regular banks. In this fictional demo, "
                "it raised its lending rate by 0.25% (25 bps). When banks pay slightly more to borrow, loans like "
                "home or business loans can become slightly costlier later—while fixed deposits may slowly pay more."
            )
        elif difficulty == "advanced":
            what = (
                "Fictional scenario: A +25 bps repo rate hike tightens short-term liquidity pricing. Transmission to "
                "external-benchmark floating loans (EBLR/RLLR) is contractually faster than MCLR-linked legacy books "
                "or term-deposit repricing, temporarily affecting net interest margins (NIMs) and credit demand."
            )
        else:
            what = loc["excerpt"]

        if lang == "hi":
            return {
                "what_happened": "[डेमो/टेम्प्लेट] काल्पनिक परिदृश्य में केंद्रीय बैंक ने नीतिगत रेपो दर में 25 बेसिस पॉइंट (0.25%) की वृद्धि की।",
                "why_it_happened": "खुदरा महंगाई को लक्ष्य सीमा में रखने और अतिरिक्त मांग को संतुलित करने के लिए आमतौर पर ब्याज दरें बढ़ाई जाती हैं।",
                "why_it_matters": "फ्लोटिंग होम/एजुकेशन/बिजनेस लोन की EMI तभी बदल सकती है जब बैंक अपनी दरें संशोधित करें; FD धारकों को धीरे-धीरे बेहतर दरें मिल सकती हैं।",
                "key_numbers": nums,
                "key_terms": defs,
                "potential_beneficiaries": ["नई FD करने वाले वरिष्ठ नागरिक व बचतकर्ता (यदि बैंक दरें बढ़ाएं)", "अतिरिक्त नकदी रखने वाले निवेशक"],
                "affected_groups": ["फ्लोटिंग होम-लोन वाले वेतनभोगी", "एजुकेशन लोन लेने वाले छात्र", "वर्किंग कैपिटल लोन वाले MSME व्यवसाय"],
                "near_term_effects": "बैंक अपनी बाहरी बेंचमार्क (EBLR) रीसेट तिथि पर नई लोन दरों की समीक्षा कर सकते हैं।",
                "longer_term_effects": "स्थिर महंगाई दीर्घकालिक क्रय शक्ति की रक्षा करती है, लेकिन ऊंची दरें कुछ समय के लिए उधार मांग धीमी कर सकती हैं।",
                "historical_context": "भारत में RBI पहले भी महंगाई चक्र के दौरान चरणबद्ध 25 bps कदमों का उपयोग करता रहा है।",
                "uncertainties": ["प्रत्येक बैंक कितनी तेजी से और कितनी दर आगे बढ़ाता है, यह उसके अनुबंध पर निर्भर करता है।", "यह एक काल्पनिक साझा डेमो परिदृश्य है।"],
                "concepts_to_learn": ["interest_rates", "inflation", "banking"],
                "follow_up_questions": [
                    "₹5,00,000 लोन पर 8.50% से 8.75% होने से EMI कितनी बदलेगी?",
                    "फिक्स्ड और फ्लोटिंग ब्याज दर में क्या अंतर है?",
                    "क्या रेपो दर बढ़ते ही सभी FD दरें तुरंत बढ़ जाती हैं?",
                ],
                "reported_facts": facts,
                "interpretations": ["नीतिगत बढ़ोतरी आम तौर पर उधार को धीरे-धीरे महंगा करती है ताकि मांग और महंगाई संतुलित रहें।"],
                "hypothetical_scenarios": ["यदि कोई बैंक 0.25% पूरा ट्रांसफर करता है तो ₹5,00,000/60 माह लोन पर EMI थोड़ा बढ़ सकती है (Member 4 कैलकुलेटर देखें)।"],
                "missing_evidence_note": None,
            }
        if lang == "gu":
            return {
                "what_happened": "[ડેમો/ટેમ્પ્લેટ] કાલ્પનિક પરિદ્રશ્યમાં મધ્યસ્થ બેંકે પોલિસી રેપો રેટમાં 25 બેસિસ પોઈન્ટ (0.25%) નો વધારો કર્યો.",
                "why_it_happened": "મોંઘવારીને નિયંત્રિત રાખવા અને માંગને સંતુલિત કરવા સામાન્ય રીતે વ્યાજ દરો વધારવામાં આવે છે.",
                "why_it_matters": "ફ્લોટિંગ હોમ/એજ્યુકેશન/બિઝનેસ લોનનો EMI ત્યારે જ બદલાઈ શકે જ્યારે બેંકો પોતાના દર સુધારે; FD ધારકોને ધીમે ધીમે વધુ વ્યાજ મળી શકે.",
                "key_numbers": nums,
                "key_terms": defs,
                "potential_beneficiaries": ["નવી FD કરનારા નિવૃત્ત બચતકર્તા (જો બેંકો દર વધારે)", "ઓછું દેવું ધરાવતા પરિવાર"],
                "affected_groups": ["ફ્લોટિંગ હોમ-લોન ધારક કર્મચારીઓ", "એજ્યુકેશન લોન લેતા વિદ્યાર્થીઓ", "વર્કિંગ કેપિટલ લોન ધરાવતા MSME"],
                "near_term_effects": "બેંકો તેમની રીસેટ તારીખે EBLR/RLLR લોન દરોની સમીક્ષા કરી શકે છે.",
                "longer_term_effects": "નિયંત્રિત મોંઘવારી લાંબા ગાળે ખરીદશક્તિ જાળવે છે, પણ ઊંચા દર ધિરાણ માંગ ધીમી કરી શકે.",
                "historical_context": "ભારતમાં મોંઘવારીના ચક્ર દરમિયાન અગાઉ પણ 25 bps ના ક્રમિક પગલાં લેવાયા છે.",
                "uncertainties": ["બેંક કેટલી ઝડપથી દર ટ્રાન્સફર કરશે તે લોન કરાર પર આધારિત છે.", "આ કાલ્પનિક શેર ડેમો પરિદ્રશ્ય છે."],
                "concepts_to_learn": ["interest_rates", "inflation", "banking"],
                "follow_up_questions": [
                    "₹5,00,000 લોન પર 8.50% થી 8.75% થવાથી EMI માં કેટલો ફેરફાર થશે?",
                    "ફિક્સ્ડ અને ફ્લોટિંગ વ્યાજ દર વચ્ચે શું તફાવત છે?",
                    "શું રેપો રેટ વધતા જ FD દર તરત વધે છે?",
                ],
                "reported_facts": facts,
                "interpretations": ["વ્યાજ દરમાં વધારો સામાન્ય રીતે ઉધાર લેવાનું ધીમે ધીમે મોંઘું બનાવે છે."],
                "hypothetical_scenarios": ["જો કોઈ બેંક સંપૂર્ણ 0.25% વધારો લાગુ કરે તો Member 4 EMI કેલ્ક્યુલેટરથી અસર ચકાસો."],
                "missing_evidence_note": None,
            }

        return {
            "what_happened": what,
            "why_it_happened": (
                "Central banks often nudge benchmark rates up to cool demand-driven inflation and anchor "
                "inflation expectations around their target range."
            ),
            "why_it_matters": (
                "A policy rate hike is distinct from a lender rate hike. Floating-rate loans reset on contract "
                "cycles, while fixed-rate borrowers see no change on existing loans and depositors may see new FD offers adjust later."
            ),
            "key_numbers": nums,
            "key_terms": defs,
            "potential_beneficiaries": [
                "New fixed-deposit savers and retirees if banks lift deposit rates",
                "Short-term debt investors reinvesting at higher yields",
            ],
            "affected_groups": [
                "Salaried employees with floating-rate home loans",
                "Students or families holding floating education loans",
                "MSMEs and businesses using working-capital credit lines",
            ],
            "near_term_effects": (
                "Lenders review external-benchmark linked loans at scheduled reset dates; stock sectors sensitive "
                "to borrowing costs may experience higher volatility."
            ),
            "longer_term_effects": (
                "If tighter rates contain inflation, real purchasing power is better protected over multi-year goals, "
                "though credit-led expansion can moderate temporarily."
            ),
            "historical_context": (
                "Monetary policy committees commonly move in 25 bps increments to gauge transmission into inflation "
                "and credit growth before committing to larger changes."
            ),
            "uncertainties": [
                "Timing and magnitude of pass-through vary across banks and loan contracts.",
                "This is a fictional shared demo scenario created for hackathon literacy exercises.",
            ],
            "concepts_to_learn": ["interest_rates", "inflation", "banking"],
            "follow_up_questions": [
                "How does a 0.25% change affect a ₹5,00,000 loan over 60 months?",
                "What is the difference between a policy repo rate and a bank's EBLR?",
                "Should fixed-deposit investors wait before locking in a tenure?",
            ],
            "reported_facts": facts,
            "interpretations": [
                "Higher benchmark rates usually raise the marginal cost of floating credit while supporting saver yields over time."
            ],
            "hypothetical_scenarios": [
                "Hypothetical lender pass-through: If a lender raised a ₹5,00,000 60-month loan from 8.50% to 8.75%, use Member 4's EMI calculator to inspect exact EMI and interest differences."
            ],
            "missing_evidence_note": None,
        }

    # Generic grounded offline template for all other articles
    return {
        "what_happened": loc["excerpt"],
        "why_it_happened": f"This development sits under the {article.primary_topic.replace('_', ' ')} theme and reflects the facts reported in the linked summary.",
        "why_it_matters": "Understanding how macro, policy, and market updates connect to everyday expenses, loans, savings, and risk helps beginners make informed decisions.",
        "key_numbers": nums,
        "key_terms": defs,
        "potential_beneficiaries": ["Readers and businesses monitoring verified updates before acting"],
        "affected_groups": ["Households", "Students", "Salaried employees", "Business owners & investors"],
        "near_term_effects": "Short-term headlines can increase attention or price swings before full details settle.",
        "longer_term_effects": "Lasting financial impact depends on follow-through in official policies, earnings, and inflation data.",
        "historical_context": "Compare this story with official regulator or publisher releases over multiple quarters rather than a single day.",
        "uncertainties": [
            "Only permitted excerpts/facts are stored; read the original publisher link for full context.",
            "This explanation is generated from a prewritten offline template when no live AI key is configured.",
        ],
        "concepts_to_learn": list({t.topic_slug for t in article.topics} or {article.primary_topic}),
        "follow_up_questions": [
            f"How does {article.primary_topic.replace('_', ' ')} affect a typical Indian household?",
            "Which verified numbers should I double-check from the original source?",
        ],
        "reported_facts": facts,
        "interpretations": ["Use this summary as educational context rather than personalized financial advice."],
        "hypothetical_scenarios": ["Stress-test your own budget or goals using Member 4's calculators before assuming a personal impact."],
        "missing_evidence_note": None if facts else "Insufficient verified facts were available beyond the article headline.",
    }


async def get_or_generate_explanation(
    db: Session,
    article: Article,
    *,
    language: str = "en",
    difficulty: str = "beginner",
    user_id: Optional[int] = None,
) -> Dict[str, Any]:
    lang = normalize_language(language)
    mode = difficulty if difficulty in {"beginner", "intermediate", "advanced", "eli15"} else "beginner"

    cached_row = (
        db.query(Explanation)
        .filter(
            Explanation.article_id == article.id,
            Explanation.article_version == article.version,
            Explanation.language == lang,
            Explanation.difficulty == mode,
        )
        .first()
    )
    if cached_row:
        return {
            "article_id": article.id,
            "article_version": article.version,
            "language": lang,
            "difficulty": mode,
            "provider": cached_row.provider,
            "model_name": cached_row.model_name,
            "is_fallback": cached_row.is_fallback,
            "is_demo": bool(article.is_demo),
            "review_status": cached_row.review_status,
            "explanation": cached_row.payload_json,
        }

    loc = localize_article(article, lang)
    system_instruction = (
        "You are SmartMoney's financial literacy explainer for Indian users. "
        "Respond strictly with valid JSON matching the exact keys of StructuredExplanationPayload. "
        "Never include HTML tags. Never give buy/sell advice or guaranteed return claims. "
        "Separate reported_facts, interpretations, and hypothetical_scenarios clearly. "
        f"Language: {lang}. Difficulty mode: {mode}."
    )
    untrusted_data = (
        f"Title: {loc['title']}\n"
        f"Excerpt: {loc['excerpt']}\n"
        f"Verified facts: {article.verified_facts_json}\n"
        f"Key numbers: {article.key_numbers_json}\n"
        f"Definitions: {article.definitions_json}\n"
        f"Topic: {article.primary_topic}"
    )

    validated, provider, model_name, is_fallback = await generate_structured_with_fallback(
        db,
        feature="news_explanation",
        language=lang,
        system_instruction=system_instruction,
        untrusted_data=untrusted_data,
        response_model=StructuredExplanationPayload,
        cache_parts={"article_id": article.id, "ver": article.version, "diff": mode},
        user_id=user_id,
        fallback_factory=lambda: _template_explanation(article, lang, mode),
    )

    payload_dict = validated.model_dump()
    try:
        db.add(
            Explanation(
                article_id=article.id,
                article_version=article.version,
                language=lang,
                difficulty=mode,
                payload_json=payload_dict,
                provider=provider,
                model_name=model_name,
                is_fallback=is_fallback,
            )
        )
        db.commit()
    except Exception:
        db.rollback()

    return {
        "article_id": article.id,
        "article_version": article.version,
        "language": lang,
        "difficulty": mode,
        "provider": provider,
        "model_name": model_name,
        "is_fallback": is_fallback,
        "is_demo": bool(article.is_demo),
        "review_status": "unreviewed",
        "explanation": payload_dict,
    }


def build_perspectives(article: Article, lang: str = "en") -> List[Dict[str, Any]]:
    """One News, Multiple Perspectives interactive cards (never modifies saved user profile)."""
    if article.id == 123 or article.primary_topic == "interest_rates":
        return [
            {
                "id": "education_borrower",
                "role_label": "Education Borrower",
                "relevance": "High",
                "policy_vs_lender": "Only floating-rate education loans may reprice after the lender updates its benchmark.",
                "direct_effect": "Higher floating interest rate can slightly increase post-study EMI or extend repayment tenure.",
                "action_to_explore": "Check whether your loan is fixed or floating and test a +0.25% move in the EMI calculator.",
                "calculator_link": "/calculators/emi?rate=8.5&change=0.25",
            },
            {
                "id": "home_loan_employee",
                "role_label": "Employee with Home Loan",
                "relevance": "High",
                "policy_vs_lender": "A 25 bps policy hike affects your home loan only if your bank passes it through on your reset date.",
                "direct_effect": "Monthly EMI or remaining tenure may rise modestly on external-benchmark linked loans.",
                "action_to_explore": "Review budget buffer and run a hypothetical rate comparison via Member 4's EMI calculator.",
                "calculator_link": "/calculators/emi?rate=8.5&change=0.25",
            },
            {
                "id": "retired_depositor",
                "role_label": "Retired Depositor",
                "relevance": "Medium",
                "policy_vs_lender": "Existing locked fixed deposits keep their contracted rate; new or renewed FDs may adjust gradually.",
                "direct_effect": "Potential mild tailwind for future deposit interest if banks raise FD rates to attract funding.",
                "action_to_explore": "Compare nominal FD yield against inflation and tax before locking long tenures.",
                "calculator_link": "/calculators/inflation",
            },
            {
                "id": "business_borrower",
                "role_label": "Business Borrower (MSME)",
                "relevance": "High",
                "policy_vs_lender": "Overdraft and cash-credit lines linked to repo/MCLR typically reprice faster than fixed term debt.",
                "direct_effect": "Working-capital interest expense may edge up, tightening margins if customer pricing stays flat.",
                "action_to_explore": "Inspect interest coverage ratio and receivable days.",
                "calculator_link": "/calculators/emi?rate=8.5&change=0.25",
            },
            {
                "id": "banking_investor",
                "role_label": "Banking Investor",
                "relevance": "Medium",
                "policy_vs_lender": "Market expectations depend on both loan repricing speed and deposit competition across banks.",
                "direct_effect": "Higher lending yields can support margins initially, while slower credit demand or deposit costs can offset gains.",
                "action_to_explore": "Read banking fundamentals before reacting to a single policy announcement.",
                "calculator_link": "/learn/banking",
            },
        ]

    return [
        {
            "id": "student",
            "role_label": "Student",
            "relevance": "Low",
            "policy_vs_lender": "General literacy focus.",
            "direct_effect": "Builds foundational understanding of how economic news shapes everyday prices and jobs.",
            "action_to_explore": f"Explore the {article.primary_topic.replace('_', ' ')} lesson.",
            "calculator_link": f"/learn/{article.primary_topic}",
        },
        {
            "id": "home_loan_employee",
            "role_label": "Salaried Employee",
            "relevance": "Medium",
            "policy_vs_lender": "Indirect household budget channel.",
            "direct_effect": "Watch recurring monthly expenses, taxes, and savings rate consistency.",
            "action_to_explore": "Model monthly budget adjustments.",
            "calculator_link": "/calculators/budget",
        },
        {
            "id": "business_borrower",
            "role_label": "Business Owner",
            "relevance": "Medium",
            "policy_vs_lender": "Input cost & demand channel.",
            "direct_effect": "Track raw material costs, FX exposure, and customer demand sensitivity.",
            "action_to_explore": "Verify official notifications before changing pricing.",
            "calculator_link": "/calculators/expense-impact",
        },
        {
            "id": "freelancer",
            "role_label": "Freelancer",
            "relevance": "Low",
            "policy_vs_lender": "Cash-flow resilience focus.",
            "direct_effect": "Maintain emergency liquidity and review client currency exposure.",
            "action_to_explore": "Review budgeting & inflation tools.",
            "calculator_link": "/calculators/inflation",
        },
        {
            "id": "retired_depositor",
            "role_label": "Retiree",
            "relevance": "Medium",
            "policy_vs_lender": "Real-return & safety focus.",
            "direct_effect": "Compare living-cost inflation against fixed-income cash flows.",
            "action_to_explore": "Explore inflation impact calculator.",
            "calculator_link": "/calculators/inflation",
        },
    ]


def build_surat_local_impact(article: Article) -> Dict[str, Any]:
    """Evidence-aware Local Economy Impact for Surat."""
    entity_vals = {e.normalized_value for e in article.entities}
    mentions_surat = "surat" in entity_vals
    is_tariff_story = "tariff" in article.title.lower() or "tariff" in article.excerpt.lower()

    sectors = []
    if article.primary_topic in {"currency", "global_economy"} or mentions_surat:
        sectors.extend([
            {
                "sector": "Diamonds & Jewellery",
                "relevance": "High" if "diamonds" in entity_vals or article.primary_topic == "currency" else "Medium",
                "note": (
                    "Rough diamonds are largely priced in USD while finished stones are exported. FX swings affect both input cost and export realization."
                    if not is_tariff_story
                    else "Verify specific HSN product coverage and official effective dates before attributing any tariff impact to Surat diamond exports."
                ),
            },
            {
                "sector": "Textiles & Apparel",
                "relevance": "High" if "textiles" in entity_vals else "Medium",
                "note": (
                    "Man-made yarn, dyes, power, and freight prices shape weaving margins; export demand responds to global retail cycles."
                    if not is_tariff_story
                    else "Do not assume Surat textile products are affected until official tariff schedules confirm HSN coverage and effective dates."
                ),
            },
            {
                "sector": "Import / Export & Logistics",
                "relevance": "Medium",
                "note": "Crude oil, shipping rates, and working-capital interest rates affect port-linked transit costs across South Gujarat.",
            },
            {
                "sector": "Manufacturing & MSME",
                "relevance": "High" if article.primary_topic == "interest_rates" else "Medium",
                "note": "Working-capital credit costs and input inflation affect small and mid-sized fabrication and processing units.",
            },
            {
                "sector": "IT & Digital Services",
                "relevance": "Low",
                "note": "Export-billed software teams mainly track USD/INR realization and overseas client budgets.",
            },
        ])
    elif article.primary_topic in {"interest_rates", "inflation", "commodities"}:
        sectors = [
            {
                "sector": "Manufacturing & MSME",
                "relevance": "High" if article.primary_topic == "interest_rates" else "Medium",
                "note": "Floating-rate working-capital loans and energy costs directly affect local MSME cash flows if lenders pass through rate moves.",
            },
            {
                "sector": "Logistics & Transport",
                "relevance": "High" if article.primary_topic in {"commodities", "inflation"} else "Low",
                "note": "Fuel price shifts influence local freight rates linking Surat industrial estates to national markets.",
            },
        ]

    return {
        "city": "Surat",
        "has_direct_local_evidence": mentions_surat,
        "evidence_caution": (
            "Tariff note: Product HSN coverage and effective dates are unverified in this demo draft; no definitive local impact is claimed."
            if is_tariff_story
            else "Local sector links are educational transmission channels, not confirmed company-level forecasts."
        ),
        "sectors": sectors,
    }


def compute_personalized_impact(
    db: Session,
    article: Article,
    profile: UserProfile,
    *,
    language: str = "en",
    perspective: str = "profile",
    personalization_enabled: bool = True,
) -> Dict[str, Any]:
    lang = normalize_language(language)
    perspectives = build_perspectives(article, lang)

    matched_factors: List[str] = []
    if personalization_enabled and profile.personalization_enabled and perspective == "profile":
        topic_set = {t.topic_slug for t in article.topics} | {article.primary_topic}
        interest_set = {i.strip().lower() for i in profile.interests}
        overlap = sorted(topic_set & interest_set)
        if overlap:
            matched_factors.append(f"Interests match: {', '.join(overlap)}")
        if profile.loans and article.primary_topic in {"interest_rates", "banking"}:
            matched_factors.append(f"Loan preference match: {', '.join(profile.loans)}")
        if profile.occupation and profile.occupation.lower() in {"salaried", "employee"} and article.primary_topic in {"interest_rates", "taxation", "inflation"}:
            matched_factors.append(f"Occupation match: {profile.occupation}")
        if profile.city and profile.city.lower() == "surat" and any(e.normalized_value == "surat" for e in article.entities):
            matched_factors.append("City match: Surat")
        if profile.financial_goals and any(g.lower() == "retirement" for g in profile.financial_goals) and article.primary_topic in {"inflation", "retirement", "mutual_funds"}:
            matched_factors.append("Financial goal match: retirement")

        relevance = "High" if len(matched_factors) >= 2 else ("Medium" if len(matched_factors) == 1 else "Low")
    else:
        matched_factors = []
        selected = next((p for p in perspectives if p["id"] == perspective), None)
        relevance = selected["relevance"] if selected else "Low"

    is_demo_fuel = article.id == 201 or article.primary_topic in {"inflation", "commodities"}
    suggested_calculator = (
        {
            "type": "emi",
            "title": "Compare ₹5,00,000 Loan at 8.50% vs 8.75%",
            "default_payload": {"principal": 500000, "annual_rate": 8.5, "months": 60, "rate_change": 0.25},
            "route": "/calculators/emi?rate=8.5&change=0.25",
        }
        if article.id == 123 or article.primary_topic == "interest_rates"
        else {
            "type": "expense-impact",
            "title": "Test ₹4,000 Monthly Petrol Expense (+5%, +10%, +15%)",
            "default_payload": {"monthly_expense": 4000, "percentage_change": 10},
            "route": "/calculators/expense-impact",
        }
        if is_demo_fuel
        else {
            "type": "budget",
            "title": "Check Household Budget Ratios",
            "default_payload": {"monthly_income": 60000, "monthly_expenses": 35000, "monthly_investments": 12000},
            "route": "/calculators/budget",
        }
    )

    payload = {
        "article_id": article.id,
        "language": lang,
        "personalization_mode": "personalized" if (personalization_enabled and profile.personalization_enabled and perspective == "profile") else f"perspective:{perspective}",
        "profile_modified": False,
        "relevance_label": relevance,
        "matched_factors": matched_factors,
        "policy_vs_lender_note": (
            "Distinction: A central bank policy rate change sets the benchmark signal; individual lenders decide when and how much to reset customer loan or FD rates."
            if article.primary_topic in {"interest_rates", "banking"}
            else None
        ),
        "effects_breakdown": {
            "expenses": "Monitor fuel, food, or recurring household bills for lagged price adjustments.",
            "loans": "Floating-rate loans adjust on contract reset cycles; fixed-rate loans stay unchanged.",
            "savings": "Check real returns (interest earned minus inflation and tax).",
            "investments": "Avoid reacting impulsively to a single headline; review asset allocation and horizon.",
            "work_and_industry": "Industry sensitivity depends on input costs, credit demand, and export/import exposure.",
            "goals": "Use Member 4's deterministic calculators to test assumptions against your goals.",
        },
        "opportunities": ["Build an emergency reserve before taking market risk", "Compare official disclosures and calculate real rupee impact"],
        "concerns": ["Single headlines rarely tell the full story", "Avoid unofficial tips or promised returns"],
        "assumptions": ["No confidence percentages are invented", "No personalized buy/sell recommendations are provided"],
        "time_horizons": {"near_term": "0–3 months (headline & contract reset window)", "longer_term": "1–5+ years (compounding & inflation effect)"},
        "perspectives": perspectives,
        "suggested_calculator": suggested_calculator,
        "local_economy": build_surat_local_impact(article),
        "recommended_links": _recommended_links_for_topic(article.id, article.primary_topic),
        "is_demo": bool(article.is_demo),
    }

    if perspective == "profile" and personalization_enabled and profile.personalization_enabled:
        try:
            db.add(
                PersonalizedImpact(
                    article_id=article.id,
                    user_id=profile.id,
                    language=lang,
                    perspective="profile",
                    relevance_label=relevance,
                    matched_factors_json=matched_factors,
                    payload_json={"relevance_label": relevance, "matched_factors": matched_factors},
                )
            )
            db.commit()
        except Exception:
            db.rollback()

    return payload


async def explain_evidence_package(
    db: Session,
    *,
    feature: str,
    language: str,
    evidence: Dict[str, Any],
    user_id: Optional[int] = None,
) -> Dict[str, Any]:
    """Shared handler for /explain/company, /explain/market, and /explain/portfolio."""
    lang = normalize_language(language)
    sources = list(evidence.get("sources") or []) if isinstance(evidence.get("sources"), list) else []

    def _fallback() -> Dict[str, Any]:
        subject = str(evidence.get("symbol") or evidence.get("name") or evidence.get("market") or feature)
        obs: List[str] = []
        factors: List[str] = []
        uncertainties: List[str] = [
            "Short-term market moves can reflect multiple overlapping drivers.",
            "Generated using SmartMoney's offline template because no live AI provider key is active.",
        ]
        out_sources = list(sources)

        if feature == "portfolio":
            trade_count = evidence.get("trade_count")
            journal_entries = evidence.get("total_journal_entries")
            closed_count = evidence.get("closed_trades_count")
            win_rate = evidence.get("closed_win_rate_pct")
            avg_hold = evidence.get("avg_holding_days")
            top_reason = evidence.get("top_reason_category")
            fomo_count = evidence.get("fomo_or_social_count") or 0
            max_conc = evidence.get("max_single_position_pct")
            sectors_count = evidence.get("sectors_count")

            if trade_count is not None:
                obs.append(f"Analyzed {trade_count} virtual trade decision(s) ({journal_entries or trade_count} journal entries).")
            if closed_count is not None:
                wr_txt = f"{win_rate}%" if win_rate is not None else "N/A"
                obs.append(f"Closed trades: {closed_count} (win rate: {wr_txt}, avg holding period: {avg_hold if avg_hold is not None else 'N/A'} days).")
            if top_reason:
                obs.append(f"Most frequent recorded decision reason: {str(top_reason).replace('_', ' ')}.")
            if max_conc is not None:
                obs.append(f"Largest single-stock concentration: {max_conc}% across {sectors_count or 0} sector(s).")

            if closed_count == 0 or (trade_count or 0) == 0:
                factors.append("Log more virtual trades and tag your reasoning beforehand to uncover meaningful behavioral patterns.")
            if closed_count and win_rate is not None and win_rate < 50:
                factors.append("Recent closed trades show a win rate below 50% — review entry timing, brokerage/STT fee impact, and exit discipline.")
            if avg_hold is not None and avg_hold == 0 and closed_count:
                factors.append("Average holding period is 0 days (same-day turnaround), where brokerage and STT fees can easily outweigh small price moves.")
            if top_reason == "fundamentals":
                factors.append("Most decisions are tagged fundamentals — pair that with a multi-week time horizon so short-term noise does not trigger early exits.")
            if fomo_count > 0:
                factors.append(f"{fomo_count} decision(s) were tagged FOMO or social media — a pre-trade checklist helps reduce impulse orders.")
            if max_conc is not None and float(max_conc) > 35:
                factors.append(f"Top position concentration ({max_conc}%) exceeds 35%, raising single-company volatility risk.")
            if not factors:
                factors.append("Keep recording decision reasons consistently and compare realized outcomes against your original thesis over time.")

            if not out_sources:
                out_sources = [{"name": "Aggregated Anonymized Paper Ledger Statistics", "type": "internal_aggregate"}]
            uncertainties = [
                "Educational behavioral feedback only — not investment advice or buy/sell guidance.",
                "Generated using SmartMoney's offline coaching template because no live AI provider key is active.",
            ]
            summary_map = {
                "en": "Anonymized behavioral review based strictly on your aggregate paper-trading statistics. No personal identity or private notes were shared.",
                "hi": "आपकी समग्र पेपर-ट्रेडिंग सांख्यिकी पर आधारित गुमनाम शैक्षिक समीक्षा। कोई निजी नोट या पहचान साझा नहीं की गई।",
                "gu": "તમારા એકત્રિત પેપર-ટ્રેડિંગ આંકડા પર આધારિત અનામી શૈક્ષણિક સમીક્ષા. કોઈ ખાનગી નોંધ કે ઓળખ શેર કરવામાં આવી નથી.",
            }
            return {
                "summary": summary_map.get(lang, summary_map["en"]),
                "observations": obs or ["No trade statistics were supplied yet."],
                "possible_factors": factors,
                "uncertainties": uncertainties,
                "sources": out_sources,
                "provider": "template",
                "is_demo_fallback": True,
            }

        if "change_pct" in evidence:
            obs.append(f"Supplied price change: {evidence['change_pct']}%")
        if "volume_ratio" in evidence:
            obs.append(f"Supplied relative volume: {evidence['volume_ratio']}x")
        if "concentration_pct" in evidence:
            obs.append(f"Supplied top concentration: {evidence['concentration_pct']}%")
        if not obs:
            obs.append(f"Limited structured evidence was provided for {subject}.")
        return {
            "summary": f"Evidence-based educational summary for {subject} ({feature}). No external prices were invented and no buy/sell advice is given.",
            "observations": obs,
            "possible_factors": [
                "Cross-check verified exchange filings, macroeconomic releases, and sector trends supplied with the evidence package."
            ],
            "uncertainties": uncertainties,
            "sources": out_sources,
            "provider": "template",
            "is_demo_fallback": True,
        }

    system_instruction = (
        f"You are SmartMoney's evidence-grounded {feature} explainer. "
        "Return strict JSON with keys: summary, observations, possible_factors, uncertainties, sources. "
        "NEVER invent quotes or recommend buying/selling. Only interpret supplied evidence. "
        f"Language: {lang}."
    )
    validated, provider, _, is_fallback = await generate_structured_with_fallback(
        db,
        feature=f"explain_{feature}",
        language=lang,
        system_instruction=system_instruction,
        untrusted_data=str(evidence)[:5000],
        response_model=EvidenceExplainResponse,
        user_id=user_id,
        fallback_factory=_fallback,
    )
    out = validated.model_dump()
    out["provider"] = provider
    out["is_demo_fallback"] = is_fallback
    return out


async def generate_quiz_wording(
    db: Session,
    *,
    topic: str,
    language: str,
    approved_facts: List[str],
    difficulty: str,
    user_id: Optional[int] = None,
) -> Dict[str, Any]:
    """Optional AI wording helper ONLY for Member 4 (Member 4 owns quiz logic & scoring)."""
    lang = normalize_language(language)

    def _fallback() -> Dict[str, Any]:
        suggestions = [
            {
                "prompt": f"Based on this verified fact about {topic.replace('_', ' ')}, what is the most accurate takeaway?",
                "hint": "Focus strictly on the stated policy or financial mechanism without assuming guaranteed outcomes.",
                "concept_focus": topic,
                "based_on_fact": fact,
            }
            for fact in approved_facts[:5]
        ]
        return {
            "topic": topic,
            "language": lang,
            "suggestions": suggestions,
            "provider": "template",
            "is_fallback": True,
        }

    system_instruction = (
        "You write educational question wording ONLY from the supplied approved facts. "
        "Do NOT score quizzes or invent facts. Return strict JSON matching QuizWordingResponse: "
        "{topic, language, suggestions:[{prompt,hint,concept_focus,based_on_fact}], provider, is_fallback}. "
        f"Language: {lang}. Difficulty: {difficulty}."
    )
    validated, provider, _, is_fallback = await generate_structured_with_fallback(
        db,
        feature="quiz_wording",
        language=lang,
        system_instruction=system_instruction,
        untrusted_data=f"Topic: {topic}\nApproved Facts:\n" + "\n".join(f"- {f}" for f in approved_facts),
        response_model=QuizWordingResponse,
        user_id=user_id,
        fallback_factory=_fallback,
    )
    out = validated.model_dump()
    out["provider"] = provider
    out["is_fallback"] = is_fallback
    return out


def build_daily_briefing(articles: List[Article], lang: str = "en") -> Dict[str, Any]:
    """Compose a concise daily financial briefing from top available articles."""
    top = articles[:4]
    bullets = [localize_article(a, lang)["title"] for a in top]
    has_demo = any(a.is_demo for a in top)
    headline = (
        "Today's SmartMoney Financial Briefing (Includes Demo Scenarios)"
        if has_demo
        else "Today's SmartMoney Financial Briefing"
    )
    return {
        "headline": headline,
        "summary": (
            "Key developments spanning interest rates, household inflation, currency moves, and investor safety. "
            "Tap any story to compare verified facts, personal impact, and linked lessons."
        ),
        "highlights": bullets,
        "generated_at": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
        "is_demo": has_demo,
    }
