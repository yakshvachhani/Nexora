"""Standard SmartMoney API response envelopes and error helpers."""
from __future__ import annotations

from typing import Any, Optional

from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse


class MarketAPIError(Exception):
    """Domain-level API error carrying HTTP status, machine code, and message."""

    def __init__(
        self,
        code: str,
        message: str,
        status_code: int = 400,
        details: Optional[dict[str, Any]] = None,
    ) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.status_code = status_code
        self.details = details or {}


def ok(
    data: Any = None,
    message: str = "Request successful",
    meta: Optional[dict[str, Any]] = None,
    status_code: int = 200,
) -> JSONResponse:
    return JSONResponse(
        status_code=status_code,
        content={
            "success": True,
            "data": data,
            "message": message,
            "meta": meta or {},
        },
    )


def err(
    code: str,
    message: str,
    status_code: int = 400,
    details: Optional[dict[str, Any]] = None,
) -> JSONResponse:
    error_body: dict[str, Any] = {"code": code, "message": message}
    if details:
        error_body["details"] = details
    return JSONResponse(
        status_code=status_code,
        content={"success": False, "error": error_body},
    )


def register_exception_handlers(app: FastAPI) -> None:
    @app.exception_handler(MarketAPIError)
    async def _handle_market_error(_request: Request, exc: MarketAPIError) -> JSONResponse:
        return err(exc.code, exc.message, exc.status_code, exc.details)

    @app.exception_handler(HTTPException)
    async def _handle_http_error(_request: Request, exc: HTTPException) -> JSONResponse:
        detail = exc.detail
        if isinstance(detail, dict):
            return err(
                str(detail.get("code", "HTTP_ERROR")),
                str(detail.get("message", "Request failed")),
                exc.status_code,
            )
        return err("HTTP_ERROR", str(detail), exc.status_code)

    @app.exception_handler(RequestValidationError)
    async def _handle_validation(_request: Request, exc: RequestValidationError) -> JSONResponse:
        messages = []
        for e in exc.errors():
            loc = ".".join(str(p) for p in e.get("loc", []) if p != "body")
            msg = e.get("msg", "Invalid value")
            messages.append(f"{loc}: {msg}" if loc else msg)
        return err(
            "VALIDATION_ERROR",
            "; ".join(messages) or "Invalid request payload",
            status_code=422,
        )

    @app.exception_handler(Exception)
    async def _handle_unexpected(_request: Request, _exc: Exception) -> JSONResponse:
        return err(
            "INTERNAL_ERROR",
            "An unexpected internal error occurred. Please try again.",
            status_code=500,
        )
