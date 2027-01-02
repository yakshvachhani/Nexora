"""Pydantic v2 request and response schemas for Member 2 AI service."""

from __future__ import annotations

from typing import Any, Dict, List, Literal, Optional

from pydantic import BaseModel, Field

LanguageCode = Literal["en", "hi", "gu"]
DifficultyMode = Literal["beginner", "intermediate", "advanced", "eli15"]
RelevanceLabel = Literal["High", "Medium", "Low"]


class VerifiedUser(BaseModel):
    id: int
    name: str
    roles: List[str] = Field(default_factory=lambda: ["user"])
    language: str = "en"
    is_demo_auth: bool = False
    auth_uid: Optional[str] = None
    email: Optional[str] = None
    auth_provider: str = "core"

    @property
    def is_admin(self) -> bool:
        return any(r.lower() in {"admin", "staff", "moderator", "reviewer"} for r in self.roles)


class UserProfile(BaseModel):
    id: int
    name: str = "Demo User"
    language: str = "en"
    occupation: Optional[str] = None
    income_range: Optional[str] = None
    knowledge_level: str = "beginner"
    risk_preference: str = "moderate"
    industry: Optional[str] = None
    city: Optional[str] = None
    interests: List[str] = Field(default_factory=list)
    loans: List[str] = Field(default_factory=list)
    financial_goals: List[str] = Field(default_factory=list)
    personalization_enabled: bool = True


class StructuredExplanationPayload(BaseModel):
    what_happened: str
    why_it_happened: str
    why_it_matters: str
    key_numbers: List[Dict[str, str]] = Field(default_factory=list)
    key_terms: List[Dict[str, str]] = Field(default_factory=list)
    potential_beneficiaries: List[str] = Field(default_factory=list)
    affected_groups: List[str] = Field(default_factory=list)
    near_term_effects: str
    longer_term_effects: str
    historical_context: str
    uncertainties: List[str] = Field(default_factory=list)
    concepts_to_learn: List[str] = Field(default_factory=list)
    follow_up_questions: List[str] = Field(default_factory=list)
    reported_facts: List[str] = Field(default_factory=list)
    interpretations: List[str] = Field(default_factory=list)
    hypothetical_scenarios: List[str] = Field(default_factory=list)
    missing_evidence_note: Optional[str] = None


class EvidenceExplainRequest(BaseModel):
    language: LanguageCode = "en"
    evidence: Dict[str, Any] = Field(default_factory=dict)


class EvidenceExplainResponse(BaseModel):
    summary: str
    observations: List[str] = Field(default_factory=list)
    possible_factors: List[str] = Field(default_factory=list)
    uncertainties: List[str] = Field(default_factory=list)
    sources: List[Dict[str, Any]] = Field(default_factory=list)
    provider: str = "template"
    is_demo_fallback: bool = False


class QuizWordingRequest(BaseModel):
    topic: str = Field(..., min_length=2, max_length=64)
    language: LanguageCode = "en"
    approved_facts: List[str] = Field(..., min_length=1, max_length=10)
    difficulty: DifficultyMode = "beginner"


class QuizWordingSuggestion(BaseModel):
    prompt: str
    hint: str
    concept_focus: str
    based_on_fact: str


class QuizWordingResponse(BaseModel):
    topic: str
    language: str
    suggestions: List[QuizWordingSuggestion]
    provider: str
    is_fallback: bool


class ChatRequest(BaseModel):
    message: str = Field(..., min_length=1, max_length=2000)
    session_id: Optional[int] = None
    language: LanguageCode = "en"
    context_type: Optional[str] = None
    context_id: Optional[str] = None
    save_history: bool = True
    regenerate_from_message_id: Optional[int] = None


class SaveAnswerRequest(BaseModel):
    message_id: Optional[int] = None
    question: str = Field(..., min_length=1, max_length=500)
    answer: str = Field(..., min_length=1, max_length=8000)
    sources: List[Dict[str, Any]] = Field(default_factory=list)
    language: LanguageCode = "en"


class ScamCheckRequest(BaseModel):
    text: str = Field(..., min_length=3, max_length=4000)
    channel: Literal["sms", "whatsapp", "email", "social_group", "loan_offer", "ipo_offer", "url_text", "other"] = "other"
    language: LanguageCode = "en"
    use_ai_explanation: bool = False


class LiveExplainRequest(BaseModel):
    title: str = Field(..., min_length=3, max_length=400)
    excerpt: str = Field(default="", max_length=1500)
    source_name: str = Field(default="Live Source", max_length=140)
    topic: str = Field(default="stock_market", max_length=64)
    sentiment: str = Field(default="neutral", max_length=24)
    canonical_url: Optional[str] = Field(default=None, max_length=800)
    language: LanguageCode = "en"


class LiveImpactRequest(BaseModel):
    title: str = Field(..., min_length=3, max_length=400)
    excerpt: str = Field(default="", max_length=1500)
    source_name: str = Field(default="Live Source", max_length=140)
    topic: str = Field(default="stock_market", max_length=64)
    sentiment: str = Field(default="neutral", max_length=24)
    canonical_url: Optional[str] = Field(default=None, max_length=800)
    language: LanguageCode = "en"
    perspective: str = Field(default="profile", max_length=64)
    personalization: bool = True


class BookmarkCreateRequest(BaseModel):
    article_id: int = Field(..., gt=0)
    note: Optional[str] = Field(default=None, max_length=255)


class ImpactCalculateRequest(BaseModel):
    calc_type: Literal["emi", "expense-impact", "inflation", "budget"]
    payload: Dict[str, Any]


class ContentReportCreateRequest(BaseModel):
    article_id: int = Field(..., gt=0)
    reason: str = Field(..., min_length=3, max_length=120)
    details: Optional[str] = Field(default=None, max_length=500)


class AdminArticleUpdateRequest(BaseModel):
    is_featured: Optional[bool] = None
    moderation_status: Optional[Literal["approved", "pending", "rejected"]] = None
    category_slug: Optional[str] = None


class AdminCategoryCreateRequest(BaseModel):
    slug: str = Field(..., min_length=2, max_length=64)
    name_en: str = Field(..., min_length=2, max_length=100)
    name_hi: str = Field(..., min_length=1, max_length=120)
    name_gu: str = Field(..., min_length=1, max_length=120)
    description: Optional[str] = Field(default=None, max_length=255)


class AdminScamRuleCreateRequest(BaseModel):
    rule_code: str = Field(..., min_length=2, max_length=64)
    title: str = Field(..., min_length=3, max_length=140)
    category: Literal[
        "promised_returns",
        "unrealistic_claims",
        "credential_request",
        "urgency",
        "advance_payment",
        "suspicious_link",
        "impersonation",
        "false_authority",
        "group_pressure",
    ]
    pattern_regex: str = Field(..., min_length=2, max_length=400)
    severity: Literal["low", "medium", "high"] = "medium"
    score_weight: int = Field(default=15, ge=1, le=50)
    explanation_en: str = Field(..., min_length=5, max_length=400)
    explanation_hi: Optional[str] = Field(default=None, max_length=450)
    explanation_gu: Optional[str] = Field(default=None, max_length=450)
    is_active: bool = True


class AdminSourceReviewRequest(BaseModel):
    source_id: int = Field(..., gt=0)
    decision: Literal["approved", "restricted", "suspended"]
    notes: Optional[str] = Field(default=None, max_length=500)


class AdminReportUpdateRequest(BaseModel):
    status: Literal["open", "reviewed", "dismissed", "resolved"]
    admin_note: Optional[str] = Field(default=None, max_length=400)


class AdminExplanationReviewRequest(BaseModel):
    review_status: Literal["unreviewed", "approved", "flagged"]
