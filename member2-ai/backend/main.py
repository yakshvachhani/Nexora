"""SmartMoney Member 2 — AI & Financial News Intelligence FastAPI Service.

Port: 8001
API prefix: /api/v1/ai
Static frontend module mount: /frontend/
Health endpoint: GET /health
"""

from __future__ import annotations

import logging
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles

from backend.config import get_settings
from backend.database import SessionLocal, init_db
from backend.routes import admin, chat, explain, news, scam
from backend.schemas.common import AppError, error_response, ok_response
from backend.services.supabase_auth import SupabaseAuthMiddleware
from backend.utils.seed_runner import seed_demo_data

logging.basicConfig(level=logging.INFO, format="%(asctime)s | %(levelname)s | %(name)s | %(message)s")
logger = logging.getLogger(__name__)

settings = get_settings()
FRONTEND_DIR = Path(__file__).resolve().parent.parent / "frontend"


@asynccontextmanager
async def lifespan(_app: FastAPI):
    init_db()
    if settings.demo_mode:
        db = SessionLocal()
        try:
            seed_demo_data(db)
        finally:
            db.close()
    yield


app = FastAPI(
    title="SmartMoney — Member 2 AI & Financial News Intelligence",
    description="News ingestion, structured explanations, personalized impact, Gemini gateway, contextual chat, and scam detection.",
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    SupabaseAuthMiddleware,
    settings_getter=get_settings,
    default_role="user",
    demo_tokens={"demo-local-token"},
    is_demo_enabled=lambda s: s.allow_demo_auth and s.app_env.lower() in {"development", "test"},
)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.exception_handler(AppError)
async def app_error_handler(_request: Request, exc: AppError) -> JSONResponse:
    return JSONResponse(status_code=exc.status_code, content=error_response(exc.code, exc.message))


@app.exception_handler(RequestValidationError)
async def validation_error_handler(_request: Request, exc: RequestValidationError) -> JSONResponse:
    first_err = exc.errors()[0] if exc.errors() else {}
    msg = first_err.get("msg", "Invalid request parameters.")
    loc = ".".join(str(x) for x in first_err.get("loc", []))
    detail = f"{loc}: {msg}" if loc else msg
    return JSONResponse(status_code=422, content=error_response("VALIDATION_ERROR", detail))


@app.exception_handler(Exception)
async def unhandled_error_handler(_request: Request, exc: Exception) -> JSONResponse:
    logger.exception("Unhandled server error: %s", exc)
    return JSONResponse(
        status_code=500,
        content=error_response("INTERNAL_ERROR", "An unexpected server error occurred."),
    )


@app.get("/health")
def health_check():
    return ok_response(
        data={
            "service": settings.service_name,
            "status": "ok",
            "version": "1.0.0",
            "port": settings.port,
            "database_driver": (
                "sqlite-dev"
                if settings.is_sqlite
                else ("postgresql" if settings.is_postgres else "mysql")
            ),
            "supabase_auth_configured": bool(settings.effective_supabase_jwks_url),
            "ai_provider": settings.ai_provider,
            "ai_key_configured": settings.has_gemini_key or settings.has_openai_key,
            "demo_mode": settings.demo_mode,
        },
        message="Member 2 AI service healthy",
    )


# Mount all Member 2 APIs under /api/v1/ai
API_PREFIX = "/api/v1/ai"
app.include_router(news.router, prefix=API_PREFIX)
app.include_router(chat.router, prefix=API_PREFIX)
app.include_router(scam.router, prefix=API_PREFIX)
app.include_router(explain.router, prefix=API_PREFIX)
app.include_router(admin.router, prefix=API_PREFIX)

# Serve frontend feature module assets under /frontend/
if FRONTEND_DIR.exists():
    app.mount("/frontend", StaticFiles(directory=str(FRONTEND_DIR)), name="frontend")
