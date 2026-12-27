"""Ask SmartMoney Chat Service (Full-page /chat and compact floating mountChat).

Security:
- Strictly enforces user_id ownership on chat sessions, messages, and saved answers.
- Supports opt-out (`save_history=False`).
- Retrieves article context from ai_articles and company facts from Member 3 /stocks/{symbol}.
- Never invents live stock quotes or gives buy/sell advice.
"""

from __future__ import annotations

import re
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from sqlalchemy.orm import Session

from backend.models.ai_models import Article, ChatMessage, ChatSession
from backend.services.ai_provider import generate_chat_reply_with_fallback
from backend.services.intelligence_service import build_article_facts, localize_article
from backend.services.service_clients import fetch_stock_facts
from backend.utils.constants import normalize_language

_SYMBOL_REGEX = re.compile(r"\b([A-Z]{2,12}\.NS|RELIANCE|TCS|INFY|HDFCBANK|ICICIBANK|SBIN|TATAMOTORS)\b")


def _extract_symbol(text: str) -> Optional[str]:
    match = _SYMBOL_REGEX.search(text or "")
    if not match:
        return None
    sym = match.group(1)
    return sym if sym.endswith(".NS") else f"{sym}.NS"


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
    sources: List[Dict[str, Any]] = []
    context_chunks: List[str] = []

    # Session verification (user isolation!)
    session: Optional[ChatSession] = None
    if session_id is not None:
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
    elif save_history:
        session = ChatSession(
            user_id=user_id,
            title=message.strip()[:72] or "New SmartMoney Chat",
            context_type=context_type,
            context_id=context_id,
            language=lang,
            history_opt_in=True,
        )
        db.add(session)
        db.flush()

    # Load article context if requested
    article: Optional[Article] = None
    if context_type == "article" and context_id and str(context_id).isdigit():
        article = db.query(Article).filter(Article.id == int(context_id)).first()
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

    # Check if user asked about a stock symbol → fetch Member 3 facts (never invent quotes)
    sym = _extract_symbol(message.upper())
    stock_note = ""
    if sym:
        stock_res = await fetch_stock_facts(sym, authorization=authorization)
        if stock_res["available"] and stock_res["data"]:
            context_chunks.append(f"Member 3 Stock Data ({sym}): {stock_res['data']}")
            sources.append({"title": f"Market data: {sym}", "type": "member3-market", "url": f"/stocks/{sym}"})
        else:
            stock_note = (
                f"\nNote: Live market facts for {sym} could not be reached from Member 3 (:8002), "
                "so no live stock price is quoted."
            )

    # Build deterministic educational fallback
    if article:
        loc = localize_article(article, lang)
        fallback_answer = (
            f"Based on Article #{article.id} ({loc['title']}): {loc['excerpt']}"
            f"{stock_note}\n\n"
            "Educational note: Verified facts are kept separate from hypotheses, and this is not a buy/sell recommendation. "
            f"You can also explore /learn/{article.primary_topic} or /quiz/{article.primary_topic}?article_id={article.id}."
        )
    else:
        fallback_answer = (
            f"Here is an educational perspective on your question: \"{message.strip()[:140]}\"."
            f"{stock_note}\n\n"
            "Key habit: separate verified facts (official RBI/SEBI releases, exchange filings, or deterministic calculators) "
            "from opinions or hype. I never invent live quotes or recommend buying/selling specific securities."
        )

    system_instruction = (
        "You are Ask SmartMoney, an Indian financial literacy assistant. "
        "Reply in concise plain text (no HTML). Cite provided context only, never invent live stock prices "
        "or guaranteed returns, and never recommend buying or selling. "
        f"Respond in language code: {lang}."
    )
    untrusted_context = (
        "\n\n".join(context_chunks)
        + f"\n\nUser question: {message.strip()}"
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

    user_msg_id = None
    assistant_msg_id = None
    if save_history and session is not None:
        now = datetime.now(timezone.utc).replace(tzinfo=None)
        u_msg = ChatMessage(
            session_id=session.id,
            user_id=user_id,
            role="user",
            content=message.strip(),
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
        db.refresh(u_msg)
        db.refresh(a_msg)
        user_msg_id = u_msg.id
        assistant_msg_id = a_msg.id

    return {
        "session_id": session.id if session else None,
        "user_message_id": user_msg_id,
        "message_id": assistant_msg_id,
        "answer": answer_text,
        "sources": sources,
        "language": lang,
        "provider": provider,
        "model_name": model_name,
        "is_fallback": is_fallback,
        "saved_to_history": bool(save_history and session is not None),
    }
