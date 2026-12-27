"""Common SmartMoney API envelope helpers and error types."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Dict, Optional

from pydantic import BaseModel, Field


def utc_iso_now() -> str:
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


class APIEnvelope(BaseModel):
    success: bool = True
    data: Any = None
    message: str = "Request successful"
    meta: Dict[str, Any] = Field(default_factory=dict)


class APIErrorDetail(BaseModel):
    code: str
    message: str


class APIErrorEnvelope(BaseModel):
    success: bool = False
    error: APIErrorDetail


class AppError(Exception):
    def __init__(self, code: str, message: str, status_code: int = 400) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.status_code = status_code


def ok_response(
    data: Any,
    message: str = "Request successful",
    meta: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    merged_meta: Dict[str, Any] = {"as_of": utc_iso_now()}
    if meta:
        merged_meta.update(meta)
    return {
        "success": True,
        "data": data,
        "message": message,
        "meta": merged_meta,
    }


def error_response(code: str, message: str) -> Dict[str, Any]:
    return {
        "success": False,
        "error": {
            "code": code,
            "message": message,
        },
    }
