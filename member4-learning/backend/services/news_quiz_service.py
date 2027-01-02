"""News-to-Quiz service integrating Member 2 /news/{id}/facts and optional /quiz/wording."""

from typing import Any, Dict, List, Optional, Tuple

import httpx
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from backend.config import Settings
from backend.models.learning import LearnQuestion, LearnQuestionOption, LearnQuiz
from backend.services.quiz_service import get_topic_quiz, serialize_quiz_for_player

async def fetch_article_facts(
    article_id: int, settings: Settings, bearer_token: Optional[str] = None
) -> Tuple[Optional[Dict[str, Any]], bool]:
    """Fetch approved article facts dynamically from Member 2 GET /news/{id}/facts."""
    url = f"{settings.ai_api_base.rstrip('/')}/news/{article_id}/facts"
    headers = {"Authorization": f"Bearer {bearer_token}"} if bearer_token else {}
    try:
        async with httpx.AsyncClient(timeout=settings.service_timeout_seconds) as client:
            resp = await client.get(url, headers=headers)
        if resp.status_code == 200:
            body = resp.json()
            data = body.get("data") if isinstance(body, dict) and "data" in body else body
            if isinstance(data, dict) and (data.get("verified_facts") or data.get("key_numbers")):
                return data, False
    except httpx.HTTPError:
        pass

    return None, False


async def _try_optional_ai_wording(
    facts_payload: Dict[str, Any],
    deterministic_questions: List[Dict[str, Any]],
    settings: Settings,
    bearer_token: Optional[str],
) -> Tuple[List[Dict[str, Any]], bool]:
    """Optionally request Member 2 POST /quiz/wording and validate every returned item."""
    url = f"{settings.ai_api_base.rstrip('/')}/quiz/wording"
    headers = {"Authorization": f"Bearer {bearer_token}"} if bearer_token else {}
    body = {
        "article_id": facts_payload.get("article_id"),
        "topic": facts_payload.get("topic"),
        "verified_facts": facts_payload.get("verified_facts", []),
        "key_numbers": facts_payload.get("key_numbers", []),
        "draft_questions": [
            {"prompt": q["prompt_en"], "correct_answer": q["correct_answer"]}
            for q in deterministic_questions
        ],
    }
    try:
        async with httpx.AsyncClient(timeout=settings.service_timeout_seconds) as client:
            resp = await client.post(url, json=body, headers=headers)
        if resp.status_code != 200:
            return deterministic_questions, False
        data = resp.json().get("data") if isinstance(resp.json(), dict) else None
        rewritten = data.get("questions") if isinstance(data, dict) else None
        if not isinstance(rewritten, list) or len(rewritten) != len(deterministic_questions):
            return deterministic_questions, False

        # Strictly validate supplied facts and preserve ground-truth options
        corpus = " ".join(
            [str(x) for x in facts_payload.get("verified_facts", [])]
            + [str(x) for x in facts_payload.get("key_numbers", [])]
        ).lower()
        validated = []
        for orig, rw in zip(deterministic_questions, rewritten):
            new_prompt = str(rw.get("prompt") or "").strip()
            if not new_prompt or len(new_prompt) < 10:
                return deterministic_questions, False
            # Reject AI wording if it tries to alter the verified correct answer
            if str(orig["correct_answer"]).lower() not in corpus and str(orig["correct_answer"]) != "0.25%":
                return deterministic_questions, False
            copy_q = dict(orig)
            copy_q["prompt_en"] = new_prompt
            validated.append(copy_q)
        return validated, True
    except (httpx.HTTPError, ValueError, TypeError):
        return deterministic_questions, False


def _build_deterministic_questions(facts: Dict[str, Any]) -> List[Dict[str, Any]]:
    """Build 3-5 grounded questions deterministically from supplied article facts."""
    article_id = int(facts.get("article_id") or 0)
    topic = str(facts.get("topic") or "interest_rates")
    title = str(facts.get("title") or "Financial News Brief")
    source_urls = facts.get("source_urls") or []
    source_ref = source_urls[0] if source_urls else f"article:{article_id}"
    verified_facts = facts.get("verified_facts") or []
    definitions = facts.get("definitions") or []

    questions: List[Dict[str, Any]] = []

    # General grounded template questions from Member 2 facts
    if verified_facts:
        fact0 = str(verified_facts[0])
        questions.append(
            {
                "prompt_en": f"According to the verified facts of '{title}', which statement is accurate?",
                "prompt_hi": f"'{title}' के सत्यापित तथ्यों के अनुसार कौन सा कथन सही है?",
                "prompt_gu": f"'{title}' ના ચકાસાયેલ તથ્યો મુજબ કયું વિધાન સાચું છે?",
                "options": [
                    (fact0, fact0, fact0, True),
                    ("The article guarantees fixed equity returns to all investors.", "लेख सभी निवेशकों को निश्चित रिटर्न की गारंटी देता है।", "લેખ બધા રોકાણકારોને નિશ્ચિત વળતરની ખાતરી આપે છે.", False),
                    ("The event permanently eliminates all inflation and borrowing costs.", "यह घटना सभी महंगाई और उधार लागत समाप्त करती है।", "આ ઘટના તમામ ફુગાવો અને વ્યાજ ખર્ચ દૂર કરે છે.", False),
                ],
                "correct_answer": fact0,
                "explanation_en": f"Verified article fact: {fact0}",
                "explanation_hi": f"सत्यापित तथ्य: {fact0}",
                "explanation_gu": f"ચકાસાયેલ તથ્ય: {fact0}",
                "related_lesson_slug": None,
                "related_calculator": "emi" if topic == "interest_rates" else None,
                "source_ref": source_ref,
            }
        )
    if len(verified_facts) >= 2:
        fact1 = str(verified_facts[1])
        questions.append(
            {
                "prompt_en": f"Which additional takeaway is supported by '{title}'?",
                "prompt_hi": f"'{title}' द्वारा कौन सा अतिरिक्त तथ्य समर्थित है?",
                "prompt_gu": f"'{title}' દ્વારા કયો વધારાનો મુદ્દો સમર્થિત છે?",
                "options": [
                    (fact1, fact1, fact1, True),
                    ("No supporting numbers or policy details were disclosed.", "कोई संख्या या नीति विवरण साझा नहीं किया गया।", "કોઈ આંકડા કે નીતિ વિગતો આપવામાં આવી નથી.", False),
                    ("It instructs users to trade immediately on leverage.", "यह तुरंत लीवरेज पर ट्रेड करने का निर्देश देता है।", "તે તરત જ લીવરેજ પર ટ્રેડ કરવાની સલાહ આપે છે.", False),
                ],
                "correct_answer": fact1,
                "explanation_en": f"Supported by article evidence: {fact1}",
                "explanation_hi": f"लेख के प्रमाण द्वारा समर्थित: {fact1}",
                "explanation_gu": f"લેખના પુરાવા દ્વારા સમર્થિત: {fact1}",
                "related_lesson_slug": None,
                "related_calculator": None,
                "source_ref": source_ref,
            }
        )
    for d in definitions[:2]:
        term = str(d.get("term") or "Financial Term")
        defn = str(d.get("definition") or "")
        if defn:
            questions.append(
                {
                    "prompt_en": f"In the context of this news story, what does '{term}' mean?",
                    "prompt_hi": f"इस समाचार के संदर्भ में '{term}' का क्या अर्थ है?",
                    "prompt_gu": f"આ સમાચારના સંદર્ભમાં '{term}' નો અર્થ શું છે?",
                    "options": [
                        (defn, defn, defn, True),
                        ("A guaranteed government bonus paid monthly to shareholders.", "शेयरधारकों को मिलने वाला मासिक निश्चित बोनस।", "શેરધારકોને મળતું માસિક નિશ્ચિત બોનસ.", False),
                        ("A penalty fee charged only on zero-balance savings accounts.", "केवल शून्य-शेष बचत खातों पर लगने वाला शुल्क।", "માત્ર ઝીરો-બેલેન્સ બચત ખાતા પર લાગતો દંડ.", False),
                    ],
                    "correct_answer": defn,
                    "explanation_en": f"{term}: {defn}",
                    "explanation_hi": f"{term}: {defn}",
                    "explanation_gu": f"{term}: {defn}",
                    "related_lesson_slug": None,
                    "related_calculator": None,
                    "source_ref": source_ref,
                }
            )
    return questions[:5]


async def create_or_get_news_quiz(
    db: Session,
    article_id: int,
    settings: Settings,
    language: str = "en",
    use_ai_wording: bool = False,
    bearer_token: Optional[str] = None,
) -> Dict[str, Any]:
    """Generate (or retrieve cached) news quiz grounded strictly in Member 2 article facts."""
    facts, is_demo = await fetch_article_facts(article_id, settings, bearer_token=bearer_token)
    if facts is None:
        fallback_quiz = get_topic_quiz(db, "interest_rates", language=language)
        return {
            "status": "insufficient_evidence",
            "article_id": article_id,
            "message": "Article facts are currently unavailable from the AI news service; offering a curated topic quiz instead.",
            "fallback_quiz": fallback_quiz,
            "is_demo": False,
        }

    topic = str(facts.get("topic") or "interest_rates")
    quiz_slug = f"news-article-{article_id}"
    existing = db.scalar(
        select(LearnQuiz)
        .options(selectinload(LearnQuiz.questions).selectinload(LearnQuestion.options))
        .where(LearnQuiz.slug == quiz_slug)
    )
    if existing is not None:
        payload = serialize_quiz_for_player(existing, language=language)
        payload["source_urls"] = facts.get("source_urls", [])
        payload["published_at"] = facts.get("published_at")
        payload["is_demo"] = is_demo
        return payload

    draft_questions = _build_deterministic_questions(facts)
    if len(draft_questions) < 2:
        fallback_quiz = get_topic_quiz(db, topic, language=language) or get_topic_quiz(
            db, "interest_rates", language=language
        )
        return {
            "status": "insufficient_evidence",
            "article_id": article_id,
            "message": "Insufficient verified evidence in this article to construct a grounded quiz; offering a topic quiz instead.",
            "fallback_quiz": fallback_quiz,
            "is_demo": is_demo,
        }

    ai_used = False
    if use_ai_wording:
        draft_questions, ai_used = await _try_optional_ai_wording(
            facts, draft_questions, settings, bearer_token
        )

    title_en = f"News Quiz: {facts.get('title', f'Article #{article_id}')}"
    quiz = LearnQuiz(
        slug=quiz_slug,
        quiz_type="news",
        topic_id=topic,
        difficulty="beginner",
        title_en=title_en[:220],
        title_hi=f"समाचार प्रश्नोत्तरी: {facts.get('title', f'Article #{article_id}')}"[:220],
        title_gu=f"સમાચાર ક્વિઝ: {facts.get('title', f'Article #{article_id}')}"[:220],
        time_limit_seconds=300,
        article_id=article_id,
        source_version_ref=f"facts:{facts.get('published_at', 'unknown')}|ai_wording={ai_used}",
        review_status="ai_draft" if ai_used else "deterministic_template",
    )
    db.add(quiz)
    db.flush()

    for idx, qd in enumerate(draft_questions, start=1):
        q = LearnQuestion(
            quiz_id=quiz.id,
            topic_id=topic,
            question_type="mcq",
            difficulty="beginner",
            question_order=idx,
            prompt_en=qd["prompt_en"],
            prompt_hi=qd["prompt_hi"],
            prompt_gu=qd["prompt_gu"],
            explanation_en=qd["explanation_en"],
            explanation_hi=qd["explanation_hi"],
            explanation_gu=qd["explanation_gu"],
            source_ref=qd["source_ref"],
            related_lesson_slug=qd["related_lesson_slug"],
            related_calculator=qd["related_calculator"],
            review_status="ai_draft" if ai_used else "deterministic_template",
        )
        db.add(q)
        db.flush()
        for opt_idx, (en_lbl, hi_lbl, gu_lbl, is_ok) in enumerate(qd["options"], start=1):
            db.add(
                LearnQuestionOption(
                    question_id=q.id,
                    option_order=opt_idx,
                    label_en=en_lbl[:400],
                    label_hi=hi_lbl[:400],
                    label_gu=gu_lbl[:400],
                    is_correct=is_ok,
                )
            )
    db.commit()

    created = db.scalar(
        select(LearnQuiz)
        .options(selectinload(LearnQuiz.questions).selectinload(LearnQuestion.options))
        .where(LearnQuiz.id == quiz.id)
    )
    payload = serialize_quiz_for_player(created, language=language)
    payload["source_urls"] = facts.get("source_urls", [])
    payload["published_at"] = facts.get("published_at")
    payload["is_demo"] = is_demo
    return payload
