"""Security helpers: sensitive-data redaction, safe text sanitization, URL checks, hashing."""

from __future__ import annotations

import hashlib
import re
from typing import Dict, List, Tuple
from urllib.parse import urlparse

# Redaction patterns executed BEFORE any optional AI provider call
_REDACTION_PATTERNS: List[Tuple[str, str, str]] = [
    ("email", r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b", "[REDACTED_EMAIL]"),
    ("pan", r"\b[A-Z]{5}[0-9]{4}[A-Z]\b", "[REDACTED_PAN]"),
    ("aadhaar", r"\b\d{4}[\s-]?\d{4}[\s-]?\d{4}\b", "[REDACTED_ID]"),
    ("phone", r"(?:\+91[\s-]?)?\b[6-9]\d{9}\b", "[REDACTED_PHONE]"),
    ("upi", r"\b[a-zA-Z0-9.\-_]{2,}@(?:oksbi|okhdfcbank|okaxis|okicici|ybl|ibl|axl|paytm|upi)\b", "[REDACTED_UPI]"),
    ("otp_pin", r"(?i)\b(otp|pin|cvv|passcode|password)\s*(?:is|:|=|-)?\s*\d{4,8}\b", r"\1 [REDACTED_CODE]"),
    ("account_num", r"\b\d{11,18}\b", "[REDACTED_ACCOUNT]"),
]


def redact_sensitive_text(text: str) -> Tuple[str, List[str]]:
    """Strip PII/credentials from untrusted text. Returns (redacted_text, redaction_types)."""
    if not text:
        return "", []
    cleaned = text
    found_types: List[str] = []
    for label, pattern, replacement in _REDACTION_PATTERNS:
        new_text, count = re.subn(pattern, replacement, cleaned)
        if count > 0:
            found_types.append(label)
            cleaned = new_text
    return cleaned, found_types


def sanitize_untrusted_text(text: str, max_chars: int = 4000) -> str:
    """Remove null bytes / control characters and clamp length before prompt inclusion."""
    if not text:
        return ""
    cleaned = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]", " ", text)
    cleaned = re.sub(r"\s+", " ", cleaned).strip()
    return cleaned[:max_chars]


def canonical_url_hash(url: str) -> str:
    normalized = (url or "").strip().lower().rstrip("/")
    return hashlib.sha256(normalized.encode("utf-8")).hexdigest()


def safe_cache_key(namespace: str, parts: Dict[str, object]) -> str:
    raw = namespace + "|" + "|".join(f"{k}={parts[k]}" for k in sorted(parts.keys()))
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def is_safe_http_url(url: str | None) -> bool:
    if not url:
        return False
    try:
        parsed = urlparse(url)
        return parsed.scheme in {"http", "https"} and bool(parsed.netloc)
    except Exception:
        return False
